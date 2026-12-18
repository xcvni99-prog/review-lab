"""Real Flask request tests, run against SQLite and isolated PostgreSQL in CI."""
from datetime import date,timedelta
import pytest
from test_app import service,login,token
import v05_policy as policy
import v05_store as store


def member(service,email,role,plan='FREE',public=1):
    email=email.strip().lower()
    c=service.app.test_client();login(c,email,role)
    with service.db() as db:
        db.execute('UPDATE users SET plan=?,public=? WHERE email=?',(plan,public,email))
        uid=db.execute('SELECT id FROM users WHERE email=?',(email,)).fetchone()['id']
    return c,uid

def post(c,path,**values):return c.post(path,data={'csrf':token(c),**values})

def html(c,path):
    response=c.get(path);assert response.status_code==200,path
    return response.get_data(as_text=True)

def portfolio_data(**changes):return dict(title='개인작업물 비공개검증',channel='인스타그램',kind='릴스',category='뷰티',url='https://example.test/private-post',image='',description='작업물 상세 설명',**changes)

def campaign_data(**changes):
    values=dict(title='신규 V05 공고',category='뷰티',channel='블로그',region='서울',minimum='0',reward='10000',capacity='500',opens=store.today(),closes=(date.fromisoformat(store.today())+timedelta(days=30)).isoformat(),benefit='제공 상품',conditions='신청 조건',description='상세 설명')
    values.update(changes);return values

@pytest.mark.parametrize('path',['/dashboard','/portfolio','/brands','/mediakit','/admin/ads','/admin/members','/campaign/templates','/reviewers?saved=1'])
def test_v05_guests_denied(service,path):assert service.app.test_client().get(path).status_code==403

def test_v05_public_plans_and_signup(service):
    c=service.app.test_client();p=html(c,'/plans')
    for price in ['8,900','10,900','9,900','11,900']:assert price in p
    p=html(c,'/register');assert '리뷰어 SNS 주제' in p
    assert post(c,'/register',name='주제회원',email='topics@example.test',password='testpass123',role='reviewer',categories=['뷰티','패션']).status_code==302
    with service.db() as db:
        row=db.execute('SELECT p.categories FROM v05_profiles p JOIN users u ON u.id=p.uid WHERE u.email=?',('topics@example.test',)).fetchone()
        assert store.categories(row['categories'])==['뷰티','패션']

@pytest.mark.parametrize('plan',policy.PLANS)
def test_v05_all_channels_and_portfolio_limits(service,plan):
    c,uid=member(service,'reviewer@example.test','reviewer',plan)
    values={'categories':['뷰티','패션'],'region':'서울','visitors':'10','public':'1','bio':'테스트 소개'}
    for i,ch in enumerate(policy.CHANNELS):values['sns'+str(i)]='https://example.test/channel'+str(i);values['followers'+str(i)]='100'
    assert post(c,'/profile',**values).status_code==302
    p=html(c,'/profile')
    for ch in policy.CHANNELS:assert ch in p
    with service.db() as db:assert db.execute('SELECT COUNT(*) AS n FROM v05_channels WHERE uid=?',(uid,)).fetchone()['n']==4
    n=policy.limit(plan,'portfolio') or 25
    for _ in range(n):assert post(c,'/portfolio',**portfolio_data()).status_code==302
    assert post(c,'/portfolio',**portfolio_data()).status_code==(302 if plan=='PREMIUM' else 400)
    assert '개인작업물 비공개검증' in html(c,'/portfolio')
    assert c.post('/portfolio',data=portfolio_data()).status_code==403
    bad=portfolio_data();bad['url']='javascript:alert(1)';assert post(c,'/portfolio',**bad).status_code==400

def test_v05_portfolio_permissions_and_favorite_privacy(service):
    r,uid=member(service,'r@example.test','reviewer')
    assert post(r,'/profile',categories=['뷰티','패션'],region='서울',visitors='0',public='1',sns0='https://example.test/public-sns').status_code==302
    assert post(r,'/portfolio',**portfolio_data()).status_code==302
    other,oid=member(service,'other@example.test','reviewer')
    with service.db() as db:item=db.execute('SELECT id FROM v05_portfolio WHERE uid=?',(uid,)).fetchone()['id']
    assert post(other,'/portfolio',action='delete',id=item).status_code==302
    free,fid=member(service,'free@example.test','advertiser','FREE');pro,pid=member(service,'pro@example.test','advertiser','PRO');premium,prid=member(service,'premium@example.test','advertiser','PREMIUM')
    for c,can in [(free,False),(pro,True),(premium,True),(other,False),(r,True),(service.app.test_client(),False)]:
        p=html(c,'/reviewer/'+str(uid));assert 'https://example.test/public-sns' in p
        assert ('https://example.test/private-post' in p)==can
        assert ('개인작업물 비공개검증' in p)==can
    assert post(free,'/reviewers/favorite',reviewer=uid,saved='1').status_code==302
    assert post(free,'/reviewers/favorite',reviewer=uid,saved='1').status_code==302
    with service.db() as db:assert db.execute('SELECT COUNT(*) AS n FROM v05_favorite_reviewers WHERE uid=?',(fid,)).fetchone()['n']==1
    assert '/reviewer/'+str(uid) in html(free,'/reviewers?saved=1&category=패션')
    assert '/reviewer/'+str(uid) not in html(free,'/reviewers?saved=1&category=여행')
    assert '/reviewer/'+str(uid) not in html(pro,'/reviewers?saved=1')
    assert post(free,'/reviewers/favorite',reviewer=uid,remove='1').status_code==302
    assert '/reviewer/'+str(uid) not in html(free,'/reviewers?saved=1')
    assert post(r,'/reviewers/favorite',reviewer=uid).status_code==403

@pytest.mark.parametrize('plan',policy.PLANS)
def test_v05_campaign_limits_and_large_capacity(service,plan):
    c,uid=member(service,'a@example.test','advertiser',plan)
    assert '공고 등록' in html(c,'/campaign/new')
    n=policy.limit(plan,'campaign') or 35
    for _ in range(n):assert post(c,'/campaign/new',**campaign_data(capacity='10000')).status_code==302
    assert post(c,'/campaign/new',**campaign_data()).status_code==(302 if plan=='PREMIUM' else 400)
    with service.db() as db:assert db.execute('SELECT COUNT(*) AS n FROM campaigns WHERE owner=?',(uid,)).fetchone()['n']==n+(plan=='PREMIUM')
    assert '신규 V05 공고' in html(c,'/dashboard')

def test_v05_application_lifecycle_and_review_banner(service):
    a,aid=member(service,'a@example.test','advertiser','PRO');b,bid=member(service,'b@example.test','advertiser');r,rid=member(service,'r@example.test','reviewer');r2,rid2=member(service,'r2@example.test','reviewer')
    assert post(a,'/campaign/new',**campaign_data(capacity='1')).status_code==302
    with service.db() as db:cid=db.execute('SELECT id FROM campaigns WHERE owner=?',(aid,)).fetchone()['id']
    path='/campaign/'+str(cid)
    assert b.get(path+'/edit').status_code==404 and b.get(path+'/applicants').status_code==404
    assert r.get(path+'/review').status_code==403
    assert post(r,path+'/apply',message='지원합니다').status_code==302
    assert post(r,path+'/apply',message='중복').status_code==302
    assert post(r2,path+'/apply',message='다른 신청자').status_code==302
    assert post(r2,path+'/cancel').status_code==302
    assert post(r2,path+'/apply',message='재신청').status_code==302
    assert post(b,path+'/applicants',reviewer=rid,status='selected').status_code==404
    assert post(a,path+'/applicants',reviewer=rid,status='selected').status_code==302
    assert post(a,path+'/applicants',reviewer=rid2,status='selected').status_code==400
    p=html(r,path+'/review');assert 'SEO 원고 진단' in p and 'https://keyword-lab.onrender.com/' in p
    assert post(r,path+'/review',title='제출 리뷰',url='https://example.test/review',note='완료').status_code==302
    assert '제출 리뷰' in html(a,path+'/applicants')
    assert post(a,path+'/applicants',reviewer=rid,status='completed').status_code==302
    assert '완료' in html(r,'/dashboard')
    assert post(a,path+'/close').status_code==302
    assert '신규 V05 공고' not in html(a,'/')
    assert post(r2,path+'/apply',message='마감').status_code==400

def test_v05_templates_and_reserved_campaign(service):
    c,uid=member(service,'pro@example.test','advertiser','PRO');f,fid=member(service,'free@example.test','advertiser')
    future=(date.fromisoformat(store.today())+timedelta(days=2)).isoformat()
    assert post(f,'/campaign/new',**campaign_data(opens=future)).status_code==400
    assert post(c,'/campaign/new',**campaign_data(title='예약 공고',opens=future)).status_code==302
    with service.db() as db:cid=db.execute('SELECT id FROM campaigns WHERE owner=?',(uid,)).fetchone()['id']
    assert '예약 공고' not in html(f,'/') and f.get('/campaign/'+str(cid)).status_code==404
    assert c.get('/campaign/'+str(cid)).status_code==200
    assert f.get('/campaign/templates').status_code==403
    for i in range(5):assert post(c,'/campaign/templates',cid=cid,name='저장'+str(i)).status_code==302
    assert post(c,'/campaign/templates',cid=cid,name='6번째').status_code==400
    with service.db() as db:tid=db.execute('SELECT id FROM v05_templates WHERE uid=?',(uid,)).fetchone()['id']
    assert '예약 공고' in html(c,'/campaign/new?template='+str(tid))
    assert '예약 공고' in html(c,'/campaign/new?copy='+str(cid))
    assert f.get('/campaign/new?copy='+str(cid)).status_code==403
    assert post(c,'/campaign/'+str(cid)+'/edit',**campaign_data(title='수정 공고')).status_code==302
    assert '수정 공고' in html(f,'/')

def test_v05_mediakit_permissions(service):
    for plan in policy.PLANS:
        c,uid=member(service,plan+'@example.test','reviewer',plan)
        assert c.get('/mediakit').status_code==(403 if plan=='FREE' else 200)
        response=c.get('/mediakit?format=pdf')
        assert response.status_code==(200 if plan=='PREMIUM' else 403)
        if plan=='PREMIUM':assert response.data.startswith(b'%PDF-')

def test_v05_ads_admin_slots_price_and_clicks(service):
    c,uid=member(service,'r@example.test','reviewer','PRO');ad,aid=member(service,'admin@example.test','advertiser');other,oid=member(service,'other@example.test','advertiser','PREMIUM')
    assert '24,300원' in html(c,'/ads?category=뷰티')
    assert post(c,'/ads',category='뷰티',days='5',starts=store.today(),price='1').status_code==302
    with service.db() as db:
        row=db.execute('SELECT * FROM v05_ads WHERE uid=?',(uid,)).fetchone();rid=row['id'];assert row['price']==24300
    assert '/ads/'+str(rid)+'/visit' not in html(ad,'/reviewers?category=뷰티')
    assert other.get('/admin/ads').status_code==403
    assert post(other,'/admin/ads',id=rid,status='active',payment_confirmed='1').status_code==403
    assert post(ad,'/admin/ads',id=rid,status='active').status_code==400
    assert post(ad,'/admin/ads',id=rid,status='active',payment_confirmed='1').status_code==302
    assert '/ads/'+str(rid)+'/visit' in html(ad,'/reviewers?category=뷰티')
    assert ad.get('/ads/'+str(rid)+'/visit').status_code==302
    with service.db() as db:
        row=db.execute('SELECT * FROM v05_ads WHERE id=?',(rid,)).fetchone()
        assert row['clicks']==row['impressions']==0
    assert post(other,'/ads/'+str(rid)+'/view').status_code==204
    assert other.get('/ads/'+str(rid)+'/visit').status_code==302
    with service.db() as db:
        row=db.execute('SELECT * FROM v05_ads WHERE id=?',(rid,)).fetchone();assert row['clicks']==1 and row['impressions']>=1
    assert post(ad,'/admin/ads',id=rid,status='stopped').status_code==302
    assert ad.get('/ads/'+str(rid)+'/visit').status_code==404
    assert '24,300원' in html(ad,'/admin/ads')
    assert post(ad,'/admin/members',uid=uid,plan='PREMIUM').status_code==302
    assert post(c,'/admin/members',uid=uid,plan='FREE').status_code==403
    assert '23,800원' in html(c,'/ads?category=뷰티')
    assert post(other,'/ads',category='뷰티',days='7',starts=store.today()).status_code==302
    assert post(ad,'/ads',category='뷰티',days='7',starts=store.today()).status_code==302
    assert post(ad,'/ads',category='뷰티',days='7',starts=store.today()).status_code==400
    with service.db() as db:aid2=db.execute('SELECT id FROM v05_ads WHERE uid=?',(oid,)).fetchone()['id']
    assert post(ad,'/admin/ads',id=aid2,status='active',payment_confirmed='1').status_code==302
    assert '/ads/'+str(aid2)+'/visit' in html(c,'/advertiser?category=뷰티')
    assert '/ads/'+str(aid2)+'/visit' in html(c,'/?category=뷰티')

def test_v05_brand_limits(service):
    c,uid=member(service,'brand@example.test','advertiser','FREE')
    assert post(c,'/brands',name='브랜드1',description='설명').status_code==302
    assert post(c,'/brands',name='브랜드2',description='설명').status_code==400
    assert '브랜드1' in html(c,'/brands')


def test_v05_opportunities_tiers_and_verified_cash(service):
    f,_=member(service,'free@example.test','reviewer');p,_=member(service,'pro@example.test','reviewer','PRO');r,_=member(service,'premium@example.test','reviewer','PREMIUM')
    today=store.today();end=(date.fromisoformat(today)+timedelta(days=10)).isoformat()
    with service.db() as db:
        for key,title,fee in [('cash','확인된 현금원고료',120000),('point','포인트 전용검증',None),('small','소액원고료',1000)]:
            db.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen,fee) VALUES(?,?,?,?,?,?,?)',('포블로그','https://4blog.net/campaign/'+key,title,end,today,today,fee))
    assert f.get('/reviewer/opportunities').status_code==403
    assert f.get('/external?mode=fee').status_code==200
    assert p.get('/reviewer/opportunities?mode=high').status_code==403
    assert '포인트 전용검증' in html(p,'/reviewer/opportunities?mode=new')
    page=html(p,'/reviewer/opportunities?mode=cash');assert '확인된 현금원고료' in page and '소액원고료' in page and '포인트 전용검증' not in page
    page=html(r,'/reviewer/opportunities?mode=high');assert '확인된 현금원고료' in page and '소액원고료' not in page


def test_v05_premium_campaign_priority(service):
    p,_=member(service,'premium@example.test','advertiser','PREMIUM');f,_=member(service,'free@example.test','advertiser')
    assert post(p,'/campaign/new',**campaign_data(title='PREMIUM 상단 공고')).status_code==302
    assert post(f,'/campaign/new',**campaign_data(title='FREE 일반 공고')).status_code==302
    page=html(f,'/');assert page.index('PREMIUM 상단 공고')<page.index('FREE 일반 공고')
