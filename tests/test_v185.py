import json
from datetime import date,timedelta
from test_app import service
from test_v05_web import post,html,member,campaign_data
from test_lab18 import photo
import v05_store as store
import v12_accounts
import campaign170


def invited(service,monkeypatch):
    a,uid=member(service,'brand185@example.test','advertiser')
    b,other=member(service,'member185@example.test','reviewer')
    with service.db() as c:
        c.execute('INSERT INTO v174_refs(uid,inviter) VALUES(?,?)',(uid,other))
    sent=[]
    monkeypatch.setattr(v12_accounts,'send_reset',lambda email,code,verify:sent.append(code))
    assert post(a,'/verify',kind='이메일').status_code==302
    assert post(b,'/verify/email',code=sent[0]).status_code==400
    return a,uid,sent[0]


def claim(service,a,uid):
    assert post(a,'/rewards').status_code==302
    with service.db() as c:
        return [dict(r) for r in c.execute("SELECT days,state FROM v183_voucher WHERE uid=? AND plan='PRO'",(uid,)).fetchall()]


def test_advertiser_email_after_listing(service,monkeypatch):
    a,uid,code=invited(service,monkeypatch)
    assert '첫 정상 공고' in html(a,'/rewards')
    assert post(a,'/campaign/new',**campaign_data()).status_code==302
    assert not claim(service,a,uid)
    assert post(a,'/verify/email',code=code).status_code==302
    for _ in range(2):assert claim(service,a,uid)==[dict(days=14,state='보관')]
    with service.db() as c:
        assert store.lock_user(c,uid)['plan']=='FREE'


def test_advertiser_qualifying_listing(service,monkeypatch):
    a,uid,code=invited(service,monkeypatch)
    assert post(a,'/verify/email',code=code).status_code==302
    assert not claim(service,a,uid)
    assert post(a,'/campaign/new',**campaign_data(reward=0,benefit='')).status_code==302
    assert not claim(service,a,uid)
    res=post(a,'/campaign/new',**campaign_data())
    cid=int(res.location.split('?')[0].split('/')[-1])
    assert post(a,f'/campaign/{cid}/close').status_code==302
    assert not claim(service,a,uid)
    with service.db() as c:
        c.execute("UPDATE users SET plan='PRO' WHERE id=?",(uid,))
    future=(date.fromisoformat(store.today())+timedelta(days=1)).isoformat()
    assert post(a,'/campaign/new',**campaign_data(opens=future)).status_code==302
    assert not claim(service,a,uid)


def test_duplicate_and_uninvited(service,monkeypatch):
    a,uid,code=invited(service,monkeypatch)
    b,other=member(service,'other185@example.test','advertiser')
    for client in (a,b):assert post(client,'/campaign/new',**campaign_data()).status_code==302
    assert post(a,'/verify/email',code=code).status_code==302
    assert claim(service,a,uid)==[dict(days=14,state='검토')]
    assert not claim(service,b,other)


def test_photo_limit_and_legacy(service):
    a,uid=member(service,'photo185@example.test','advertiser')
    data=campaign_data()
    assert not a.get('/photo-options').json['enabled']
    assert 'name="photo3"' not in html(a,'/campaign/new')
    assert post(a,'/campaign/new',upload0=photo(),**data).status_code==400
    assert post(a,'/campaign/new',photo3='https://example.test/4',**data).status_code==400
    with service.db() as c:c.execute('UPDATE v180_config SET capacity=1048576')
    assert post(a,'/campaign/new',upload3=photo(),**data).status_code==400
    assert post(a,'/campaign/new',upload0=photo(),**data).status_code==302
    with service.db() as c:
        assert store.one(c,'SELECT size FROM v180_media')['size']<=100000
        cid=store.one(c,'SELECT id FROM campaigns WHERE owner=?',(uid,))['id']
        old=['https://example.test/'+str(i) for i in range(4)]
        c.execute('UPDATE v170_details SET payload=? WHERE cid=?',(json.dumps(dict(images=old)),cid))
    data.update({f'photo{i}':url for i,url in enumerate(old[:3])})
    assert post(a,f'/campaign/{cid}/edit',**data).status_code==302
    with service.db() as c:assert campaign170.get(c,cid)['images']==old
