from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from test_app import service, login
from test_v05_web import post, html, campaign_data
import promo160 as promo
import v05_store as store
import pytest


def signup(c,number,role='reviewer',code='NEIGHBOR'):
    c.get('/register')
    return post(c,'/register',email=f'join{number}@example.test',name='이웃',role=role,
                password='testpass123',business='테스트 업체',industry='뷰티',invite=code)


def enter(c,n):
    assert post(c,'/login',email=f'join{n}@example.test',password='testpass123').status_code==302
    c.get('/')


@pytest.mark.parametrize('role,days',[('reviewer',30),('advertiser',60)])
def test_grant_and_expiry(service,monkeypatch,role,days):
    c=service.app.test_client()
    assert '합산 50명' in html(c,'/register?invite=NEIGHBOR')
    assert 'PREMIUM' in c.get('/invite/check?invite=neighbor').json['message']
    assert signup(c,1,role,' neighbor ').status_code==302
    enter(c,1)
    with service.db() as db:
        row=db.execute('SELECT * FROM v160_grants').fetchone()
        assert row['expires']-row['granted']==days*promo.DAY
        assert store.lock_member(db,row['uid'])['plan']=='PREMIUM'
        assert store.lock_user(db,row['uid'])['plan']=='FREE'
        for table in ['v07_orders','v07_subscriptions','rl_manual_plans']:
            assert not db.execute('SELECT * FROM '+table).fetchall()
    assert '얼리버드' in html(c,'/my/event')
    if role=='advertiser':
        assert '무제한' in html(c,'/campaign/new')
        assert post(c,'/campaign/new',**campaign_data()).status_code==302
    else:
        assert 'PRO 이상 회원에게 제공' not in html(c,'/mediakit')
    monkeypatch.setattr(promo,'now',lambda:row['expires'])
    result=html(c,'/my/event')
    assert '종료' in result and '얼리버드' in result and '현재 이용 등급 FREE' in result
    if role=='advertiser':
        assert '3건' in html(c,'/campaign/new')
    else:
        denied=c.get('/mediakit')
        assert denied.status_code==403 and 'PRO 이상 회원에게 제공' in denied.get_data(as_text=True)


def test_conflict_and_no_code(service):
    c=service.app.test_client()
    assert signup(c,1,code='UNKNOWN').status_code==400
    assert signup(c,1,code='').status_code==302
    assert signup(c,1).status_code==409
    assert signup(c,2).status_code==302
    with service.db() as db:
        assert promo.event(db,'NEIGHBOR')['issued']==1
        uid=db.execute('SELECT uid FROM v160_grants').fetchone()['uid']
        db.execute("UPDATE users SET plan='PRO' WHERE id=?",(uid,))
        assert store.lock_member(db,uid)['plan']=='PREMIUM'
        db.execute('UPDATE v160_grants SET expires=0 WHERE uid=?',(uid,))
        assert store.lock_member(db,uid)['plan']=='PRO'


def test_control(service):
    c=service.app.test_client()
    assert c.get('/admin/events').status_code==403
    login(c,'viewer@example.test')
    assert c.get('/admin/events').status_code==403
    a=service.app.test_client()
    login(a)
    assert 'NEIGHBOR' in html(a,'/admin/events')
    assert a.post('/admin/events',data={'action':'stop'}).status_code==403
    assert post(a,'/admin/events',action='stop',code='NEIGHBOR',revision=1).status_code==303
    assert signup(service.app.test_client(),2).status_code==400
    assert post(a,'/admin/events',action='start',code='NEIGHBOR',revision=2).status_code==303
    t=promo.now()
    fields=dict(code='HELLO',name='새 이벤트',plan='PRO',capacity=1,reviewer=7,advertiser=0,
                starts=promo.display(t-600,'%Y-%m-%dT%H:%M'),ends=promo.display(t+3600,'%Y-%m-%dT%H:%M'))
    assert post(a,'/admin/events',action='create',**fields).status_code==303
    assert signup(service.app.test_client(),3,'advertiser','HELLO').status_code==400
    assert signup(service.app.test_client(),3,code='HELLO').status_code==302
    assert signup(service.app.test_client(),4,code='HELLO').status_code==400
    assert '지급 1 / 1명' in html(a,'/admin/events')
    fields.update(capacity=2,plan='PREMIUM')
    assert post(a,'/admin/events',action='edit',revision=1,**fields).status_code==303
    assert post(a,'/admin/events',action='edit',revision=1,**fields).status_code==400
    with service.db() as db:
        assert db.execute('SELECT plan FROM v160_grants').fetchone()['plan']=='PRO'


def test_last_slot_concurrent(service):
    with service.db() as db:
        db.execute("UPDATE v160_events SET issued=49 WHERE code='NEIGHBOR'")
    barrier=Barrier(2)
    def race(role):
        c=service.app.test_client()
        barrier.wait(timeout=10)
        return signup(c,role,role).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(race,['advertiser','reviewer']))==[302,400]
    with service.db() as db:
        assert promo.event(db,'NEIGHBOR')['issued']==50
        assert db.execute('SELECT COUNT(*) AS n FROM v160_grants').fetchone()['n']==1
        assert db.execute('SELECT COUNT(*) AS n FROM users').fetchone()['n']==1


def test_paid_upgrade_during_trial(service,monkeypatch):
    import v07_store as billing
    from v05_policy import PRICES
    c=service.app.test_client()
    assert signup(c,30).status_code==302
    with service.db() as db:
        uid=db.execute('SELECT uid FROM v160_grants').fetchone()['uid']
        ref=billing.order(db,uid,'PRO')
        billing.confirm(db,ref,'local-trial-test',PRICES['reviewer'][1])
        assert not db.execute('SELECT * FROM rl_manual_plans').fetchall()
        assert store.lock_member(db,uid)['plan']=='PREMIUM'
        assert store.lock_user(db,uid)['plan']=='PRO'
        monkeypatch.setattr(promo,'now',lambda:4102444800)
        assert store.lock_member(db,uid)['plan']=='PRO'
        assert db.execute('SELECT plan FROM v07_subscriptions').fetchone()['plan']=='PRO'


def test_window_and_restart(service,monkeypatch):
    c=service.app.test_client()
    with service.db() as db:
        e=promo.event(db,'NEIGHBOR')
        assert e['ends']-e['starts']==30*promo.DAY
        monkeypatch.setattr(promo,'now',lambda:e['ends'])
        promo.migrate(db)
        assert promo.event(db,'NEIGHBOR')==e
    assert signup(c,41).status_code==400
    assert '종료된' in html(c,'/register?invite=NEIGHBOR')
    monkeypatch.setattr(promo,'now',lambda:e['starts']-1)
    assert signup(c,41).status_code==400
    monkeypatch.setattr(promo,'now',lambda:e['starts'])
    assert signup(c,41).status_code==302
