from datetime import date
import io
from PIL import Image
from test_app import service,login
from test_workspace17 import setup_campaign
from test_v05_web import post,html,member,campaign_data
import v05_store as s
import lab18


def photo():
    buf=io.BytesIO()
    Image.new('RGB',(1400,900),'green').save(buf,'JPEG',exif=b'Exif\x00\x00')
    buf.seek(0)
    return buf,'sample.jpg'


def test_media(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    assert not a.get('/photo-options').json['enabled']
    assert post(a,'/campaign/new',upload0=photo(),**data).status_code==400
    with service.db() as db:
        assert s.count(db,'SELECT COUNT(*) AS n FROM campaigns')==1
        db.execute('UPDATE v180_config SET capacity=1048576')
    assert post(a,'/campaign/new',upload0=(io.BytesIO(b'bad'),'x.jpg'),**data).status_code==400
    assert post(a,'/campaign/new',upload0=photo(),**data).status_code==302
    with service.db() as db:
        k=s.one(db,'SELECT id FROM v180_media')['id']
    img=Image.open(io.BytesIO(b.get('/photo/'+k).data))
    assert img.format=='WEBP' and img.width<=1280 and not img.getexif()
    other,_=member(service,'other18@example.test','advertiser')
    assert post(other,'/campaign/new',**dict(data,photo0='/photo/'+k)).status_code==400


def test_verification(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    admin=service.app.test_client()
    login(admin)
    path='/admin/verification'
    assert a.get(path).status_code==403
    assert post(admin,path,capacity='1',proof='yes',confirmed='yes',rewards='yes').status_code==302
    assert post(a,'/verify',kind='사업자',company='test',number='0000000000',address='sample',representative='sample',proof=photo(),agree='1').status_code==302
    with service.db() as c:key=s.one(c,"SELECT id FROM v181_check WHERE kind='사업자'")['id']
    url=path+'/'+key+'/document'
    assert b.get(url).status_code==403
    assert admin.get(url).status_code==200
    assert post(admin,path,id=key,action='승인').status_code==302
    assert admin.get(url).status_code==404
    assert '사업자 확인' in html(b,'/campaign/'+str(cid))
    assert '처리 기록' in html(admin,path)
    assert post(b,'/verify',kind='SNS',url='https://instagram.com.evil.test/user').status_code==400
    assert post(b,'/verify',kind='SNS',url='https://blog.naver.com/reviewtest').status_code==302
    assert '소개란에 게시할' in html(b,'/verify')
    assert post(a,'/verify',kind='SNS',url='https://blog.naver.com/reviewtest/').status_code==409


def test_recommend(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    assert post(b,'/recommend',topic='뷰티',region='서울',channel='블로그',kind='배송형').status_code==302
    assert data['title'] in html(b,'/recommend')
    assert '<h2>조건별 추천 공고</h2>' in html(b,'/')
    assert post(b,'/recommend',off='on').status_code==302
    assert '<h2>나에게 맞는 체험단</h2>' not in html(b,'/')
    assert '<h2>조건별 추천 공고</h2>' not in html(b,'/')
    assert lab18.weighted([('x',True,20)]) is None


def test_reward(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    post(a,'/friends')
    assert a.get('/friends/qr.svg').status_code==200
    with service.db() as c:
        c.execute('INSERT INTO v174_refs(uid,inviter) VALUES(?,?)',(uid,owner))
        c.execute("INSERT INTO v181_check(id,uid,kind,identity,state) VALUES('a',?,'SNS','channel','승인')",(uid,))
    for _ in range(2):assert post(b,'/rewards').status_code==302
    with service.db() as c:
        assert s.count(c,'SELECT COUNT(*) AS n FROM v183_voucher')==1
        key=s.one(c,'SELECT id FROM v183_voucher')['id']
    assert post(a,'/rewards',activate=key).status_code==409
    assert post(b,'/rewards',activate=key).status_code==302
    assert post(b,'/rewards',activate=key).status_code==409
    assert '종료' in html(b,'/rewards')
    with service.db() as c:
        assert s.lock_member(c,uid)['plan']=='PRO'
        assert s.lock_user(c,uid)['plan']=='FREE'


def test_repeat(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    form=dict(cid=cid,anchor=s.today(),cycle='월',count=1,interval=7,duration=7,gap=2,period=14,grace=7,capacity=10)
    assert post(a,'/repeat',op='save',**form).status_code==403
    with service.db() as c:c.execute("UPDATE users SET plan='PRO' WHERE id=?",(owner,))
    assert '발표' in post(a,'/repeat',op='preview',**form).get_data(as_text=True)
    assert post(a,'/repeat',op='save',**form).status_code==302
    assert '1차' in html(a,'/repeat')
    html(b,'/direct')
    with service.db() as c:
        assert s.count(c,'SELECT COUNT(*) AS n FROM v184_round')==1
        assert s.count(c,'SELECT COUNT(*) AS n FROM campaigns')==2
        assert s.count(c,'SELECT COUNT(*) AS n FROM v05_applications')==0
    assert b.get('/repeat').status_code==403


def test_month_end():
    anchor=date(2028,1,31)
    d=lab18.advance(anchor,anchor,'월',7)
    assert d==date(2028,2,29)
    assert lab18.advance(d,anchor,'월',7)==date(2028,3,31)

def test_cap_and_repeat_offer(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    with service.db() as c:
        c.execute("UPDATE users SET plan='PRO' WHERE id IN (?,?)",(owner,uid))
        c.execute("INSERT INTO v06_jobs(advertiser,reviewer,title,status,created) VALUES(?,?,'done','completed',?)",(owner,uid,s.stamp()))
    post(b,'/recommend',consent='on')
    assert post(a,'/repeat',op='flag',target=uid,flag='즐겨찾기').status_code==302
    form=dict(cid=cid,anchor=s.today(),cycle='월',count=3,interval=7,duration=7,gap=2,period=14,grace=7,capacity=10,send='on')
    assert post(a,'/repeat',op='save',**form).status_code==302
    html(b,'/direct')
    with service.db() as c:
        assert s.count(c,'SELECT COUNT(*) AS n FROM proposals WHERE receiver=?',(uid,))==1
        for i in range(5):
            c.execute("INSERT INTO v183_voucher VALUES(?,?,'PREMIUM',7,?,0,0,'보관')",(str(i),uid,s.today()))
        assert s.count(c,'SELECT COUNT(*) AS n FROM v183_voucher WHERE uid=?',(uid,))==5
    assert '5 / 5명' in html(b,'/rewards')


def test_referrer_claim(service):
    a,owner,b,uid,cid,data=setup_campaign(service)
    third,inviter=member(service,'friend18@example.test','reviewer')
    with service.db() as c:
        c.execute('INSERT INTO v174_refs(uid,inviter) VALUES(?,?)',(uid,inviter))
        c.execute("INSERT INTO v05_applications(cid,reviewer,status,created) VALUES(?,?,'completed',?)",(cid,uid,s.stamp()))
        j=s.one(c,"INSERT INTO v06_jobs(advertiser,reviewer,cid,title,status,created) VALUES(?,?,?,'job','completed',?) RETURNING id",(owner,uid,cid,s.stamp()))
        c.execute("INSERT INTO v06_submissions(jid,title,url,note,created) VALUES(?,'title','https://example.test/post','',?)",(j['id'],s.stamp()))
    for _ in range(2):assert post(third,'/rewards').status_code==302
    with service.db() as c:
        assert s.count(c,"SELECT COUNT(*) AS n FROM v183_voucher WHERE uid=? AND plan='PREMIUM'",(inviter,))==1
