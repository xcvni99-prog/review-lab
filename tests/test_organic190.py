import io
import json
import re
from datetime import date, timedelta
from xml.etree import ElementTree as ET

from test_app import service, login
from test_v05_web import html, post, member, campaign_data
from organic190 import BASE, catalog, AREAS
import v05_store as s


def admin(service):
    c=service.app.test_client()
    login(c)
    return c


def urls(c):
    return {e.text.removeprefix(BASE) for e in ET.fromstring(c.get('/sitemap.xml').data).findall('.//{*}loc')}


def insert(c,n,url=None):
    link=url or 'https://example.test/listing/'+str(n)
    c.execute("""INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen,region,channel,kind,benefit)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",('레뷰',link,'송도 카페 '+str(n),s.today(),s.today(),s.today(),'인천 송도','블로그','방문형','음료'))
    return link


def test_public190(service):
    guest=service.app.test_client()
    assert BASE+'/sitemap.xml' in html(guest,'/robots.txt')
    assert guest.get('/admin/seo').status_code==403
    assert guest.get('/not-a-page').status_code==404
    assert 'noindex' in html(guest,'/community')
    assert 'noindex' in html(guest,'/login')
    for path in ['/research','/bloggers','/brands/guide','/research/apply']:
        body=html(guest,path)
        assert BASE+path in body and '<h1>' in body and 'og:description' in body
        data=json.loads(re.search('<script type="application/ld\\+json">(.*?)</script>',body).group(1))
        assert data['url']==BASE+path
    listing=urls(guest)
    assert len([p for p in listing if p.startswith('/research/')])==12
    assert not any(p.startswith(('/admin','/community','/login','/rewards')) for p in listing)
    assert all(guest.get('/campaigns/region/'+slug).status_code==200 for slug in AREAS.values())


def test_verify190(service):
    a=admin(service)
    guest=service.app.test_client()
    for engine in ('naver','google','bing'):
        filename='BingSiteAuth.xml' if engine=='bing' else engine+'123456789.html'
        body='<users><user>123456789</user></users>' if engine=='bing' else engine+'-site-verification: '+filename
        assert post(a,'/admin/seo',op='verify',engine=engine,filename=filename,file_body=body,token_value='testcode123').status_code==302
        assert html(guest,'/'+filename)==body
    assert html(guest,'/').count('content="testcode123"')==3
    assert post(a,'/admin/seo',op='verify',engine='google',filename='google123456.html',file_body='<script>alert(1)</script>').status_code==400
    assert post(a,'/admin/seo',op='import',engine='google',day=s.today(),csv=(io.BytesIO(b'path,query,impressions,clicks,position\n/research,blog,100,10,4.5'),'x.csv')).status_code==302
    assert '10.00%' in html(a,'/admin/seo')


def test_facets190(service):
    guest=service.app.test_client()
    before=guest.get('/sitemap.xml')
    assert guest.get('/sitemap.xml',headers={'If-None-Match':before.headers['ETag']}).status_code==304
    with service.db() as c:
        for i in range(5):insert(c,i)
        insert(c,0,'https://example.test/listing/0?utm_source=abc')
        items,groups,labels,hidden,aliases=catalog(c)
        assert len(items)==5 and aliases
        path=next(iter(items))
        link=items[path]['url'].split('?')[0]
    listing=urls(guest)
    for p in ('region/incheon','category/cafe','channel/blog','type/visit','region/incheon/songdo'):
        assert '/campaigns/'+p in listing
        body=html(guest,'/campaigns/'+p)
        assert '송도 카페' in body
    assert '송도 카페' not in html(guest,'/campaigns/region/seoul')
    assert path in listing and '원문에서 신청' in html(guest,path)
    with service.db() as c:c.execute("UPDATE external_campaigns SET deadline='2001-01-01' WHERE url LIKE ?",(link+'%',))
    assert path not in urls(guest) and guest.get(path).status_code==404
    with service.db() as c:c.execute("UPDATE external_campaigns SET hidden=1")
    assert '/campaigns/region/incheon' not in urls(guest)


def test_article190(service):
    a=admin(service)
    guest=service.app.test_client()
    other,_=member(service,'reader190@example.test','reviewer')
    edit=dict(op='article',slug='draft-test',title='새 원고',body='비공개 글 <script>',headline='새 가이드',summary='설명')
    for state in ['draft','private','scheduled','public','deleted']:
        assert post(a,'/admin/seo',state=state,publish='2099-10-01T00:00',**edit).status_code==302
        path='/research/draft-test'
        if state=='public':
            assert path in urls(guest) and '비공개 글 &lt;script&gt;' in html(guest,path)
        else:
            assert path not in urls(guest) and other.get(path).status_code==404
        if state=='draft':
            assert 'noindex' in html(a,'/admin/seo/preview/draft-test')
            assert other.get('/admin/seo/preview/draft-test').status_code==403
            assert post(other,'/admin/seo',state=state,**edit).status_code==403
        if state=='scheduled':
            assert post(a,'/admin/seo',state=state,publish='2020-01-01T00:00',**edit).status_code==302
            assert path in urls(guest)


def test_ads190(service):
    c=service.app.test_client()
    with service.db() as db:
        for role,n in [('advertiser',4),('reviewer',6)]:
            for i in range(n):
                uid=s.one(db,"INSERT INTO users(name,role,public) VALUES(?,?,1) RETURNING id",(role+str(i),role))['id']
                db.execute("""INSERT INTO v05_ads(uid,role,category,days,plan,price,starts,ends,status,created)
                              VALUES(?,?,'뷰티',7,'FREE',1,?,?,'active',?)""",
                           (uid,role,s.today(),(date.fromisoformat(s.today())+timedelta(days=7)).isoformat(),s.stamp()))
            assert len(s.visible_ads(db,role,'뷰티'))==n-1
    for path,n in [('/',3),('/advertiser',3),('/reviewers',5)]:
        assert html(c,path).count('<article class="v130-ad-card">')==(3 if path=='/' else 0)
        assert html(c,path+'?category=뷰티').count('<article class="v130-ad-card">')==n


def test_seo_access_return(service):
    client=service.app.test_client()
    denied=client.get('/admin/seo')
    assert denied.status_code==403 and 'no-store' in denied.headers['Cache-Control']
    assert '관리자 로그인이 필요합니다' in denied.text and '/login?next=/admin/seo' in denied.text
    assert 'name="next" value="/admin/seo"' in html(client,'/login?next=/admin/seo')
    login(client,'reader190@example.test')
    denied=client.get('/admin/seo')
    assert denied.status_code==403 and '관리자 권한이 없습니다' in denied.text
    assert 'name="body"' not in denied.text
    admin(service)
    credentials=dict(email='admin@example.test',password='testpass123')
    result=post(client,'/login',next='/admin/seo',**credentials)
    assert result.location=='/admin/seo'
    assert 'name="body"' in html(client,result.location)
    for target in ('//example.test/admin/seo','/admin/seo/preview/test','/admin/seo?edit=test'):
        client.get('/login')
        assert post(client,'/login',next=target,**credentials).location=='/'
