from test_app import service
from test_v05_web import post, html, member, campaign_data
import v05_store as s
import re


def setup_campaign(service):
    a,owner=member(service,'brand17@example.test','advertiser')
    b,uid=member(service,'viewer17@example.test','reviewer')
    data=campaign_data(kind='배송형',extra=['릴스','쇼츠'],multi='all',keywords='서울, 맛집',
                       photo0='https://example.test/pic',mission='original',due='2099-01-01')
    res=post(a,'/campaign/new',**data)
    assert res.status_code==302
    cid=int(res.location.split('?')[0].split('/')[-1])
    return a,owner,b,uid,cid,data


def test_direct_details(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    path='/campaign/'+str(cid)
    assert 'original' in html(a,path+'/edit')
    assert 'reviewKeyword=' in html(b,path)
    assert 'example.test/pic' in html(b,'/direct?sort=rapid&channel=쇼츠&kind=배송형')
    assert 'example.test/pic' not in html(b,'/direct?kind=방문형')
    for key,val in [('photo0','http://localhost'),('extra','invalid'),('announce','2001-01-01')]:
        assert post(a,path+'/edit',**dict(data,**{key:val})).status_code==400
    assert post(b,path+'/apply',message='ok').status_code==302
    assert post(a,path+'/edit',**dict(data,mission='updated')).status_code==302
    assert post(b,path+'/apply',message='again').status_code==302
    for client in (a,b):
        content=html(client,'/terms/'+str(cid))
        assert 'original' in content and 'updated' in content
    with service.db() as c:
        assert s.count(c,'SELECT COUNT(*) AS n FROM v173_terms WHERE reviewer=?',(uid,))==1
    other,_=member(service,'other17@example.test','reviewer')
    assert other.get('/terms/'+str(cid)).status_code==404


def test_compare_and_activity(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    assert post(b,'/discover',area='서울',topic='뷰티').status_code==302
    assert post(a,'/campaign/new',**campaign_data(title='newmatch')).status_code==302
    assert 'newmatch' in html(b,'/notifications')
    for _ in range(2):
        assert post(b,'/discover',ref=str(cid)).status_code==302
    url='https://example.test/offer'
    with service.db() as c:
        c.execute("INSERT INTO external_campaigns(url,source,title,deadline,first_seen,last_seen) VALUES(?,?,?,?,?,?)",
                  (url,'레뷰','external17','2099-01-01',s.today(),s.today()))
    assert post(b,'/discover',ref=url).status_code==302
    assert 'external17' in html(b,'/discover')
    assert 'external17' not in html(a,'/discover')
    assert post(b,'/activity',url=url).status_code==302
    assert post(b,'/activity',url=url,due=s.today(),state='선정',fee='12345').status_code==302
    assert '12,345원' in html(b,'/activity')
    assert 'external17' not in html(a,'/activity')
    assert post(b,'/activity',url=url,remove='1').status_code==302
    assert 'external17' not in html(b,'/activity')


def test_schedule(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    with service.db() as c:
        c.execute('INSERT INTO v06_jobs(advertiser,reviewer,title,created) VALUES(?,?,?,?)',(owner,uid,'test',s.stamp()))
        jid=s.one(c,'SELECT id FROM v06_jobs WHERE reviewer=?',(uid,))['id']
    path='/schedule/'+str(jid)
    other,_=member(service,'other17@example.test','reviewer')
    assert other.get(path).status_code==404
    assert post(b,path,action='propose',due='2099-01-02').status_code==302
    assert post(b,path,action='accept',due='2099-01-02').status_code==403
    assert '수락' in html(a,path)
    assert post(a,path,action='accept',due='2099-01-02').status_code==302
    assert post(a,path,action='reject',due='2099-01-02').status_code==409
    assert '2099-01-02' in html(b,'/activity?month=2099-01')


def test_referral(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    assert post(b,'/friends').status_code==302
    url=re.search(r'/register\?ref=[\w-]{24}',html(b,'/friends')).group()
    guest=service.app.test_client()
    assert '친구 초대' in html(guest,url)
    assert post(guest,'/register',name='친구',role='reviewer',email='friend17@example.test',
                password='testpass123',ref=url.split('=')[1]).status_code==302
    assert post(b,'/friends',claim='1').status_code==302
    assert '활동 확인 0' in html(b,'/friends')
    with service.db() as c:
        new=s.one(c,'SELECT uid FROM v174_refs WHERE inviter=?',(uid,))['uid']
        c.execute("INSERT INTO v05_applications(cid,reviewer,status,message,created) VALUES(?,?,'completed','ok',?)",(cid,new,s.stamp()))
        jid=s.one(c,"INSERT INTO v06_jobs(advertiser,reviewer,cid,title,status,created) VALUES(?,?,?,'campaign','completed',?) RETURNING id",(owner,new,cid,s.stamp()))['id']
        c.execute("INSERT INTO v06_submissions(jid,title,url,note,created) VALUES(?,'post','https://example.test/post','',?)",(jid,s.stamp()))
    for _ in range(2):assert post(b,'/friends',claim='1').status_code==302
    assert '활동 확인 1' in html(b,'/friends')
