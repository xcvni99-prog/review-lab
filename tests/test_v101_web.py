"""Actual Flask request tests. CI runs on SQLite and PostgreSQL without making charges."""
import pytest
from urllib.parse import urlsplit,parse_qs
from test_app import service,token
from test_v05_web import member,post,html
from test_payment_web import signed
from test_payment_bridge import event
from payment_catalog import SUB, ADS, PRODUCTS
import v05_store as s


def activate(monkeypatch):
    monkeypatch.setenv('GROBLE_WEBHOOK_SECRET','test-secret')
    monkeypatch.setenv('GROBLE_PAYMENTS_ENABLED','1')


def checkout_redirect(response,code):
    assert response.status_code==303
    url=urlsplit(response.location)
    assert (url.scheme,url.netloc,url.path)==('https','www.groble.im','/payment/'+code)
    ref=parse_qs(url.query)['ref'][0]
    assert ref.startswith(('rl_sub_','rl_ad_'))
    return ref


def test_public_payment_pages(service,monkeypatch):
    activate(monkeypatch)
    c=service.app.test_client()
    assert '/login?' in html(c,'/plans') and '/register?' in html(c,'/plans')
    body=html(c,'/ads')
    for _,(_,_,days,price) in PRODUCTS.items():
        if days:assert f'{price:,}원' in body
    assert '로그인하고 광고 신청' in body
    assert '로그인 후' in html(c,'/billing')
    assert '로그인 후' in html(c,'/support')
    assert post(c,'/billing/checkout',role='reviewer',plan='PRO').status_code==403
    assert post(c,'/ads',action='checkout',role='reviewer',plan='FREE',category='뷰티',days=5,starts=s.today()).status_code==403
    assert post(c,'/billing/ad-checkout',id=1).status_code==403
    assert post(c,'/support',topic='결제·환불',message='guest').status_code==403


@pytest.mark.parametrize('role,plan',SUB)
def test_plan_to_checkout(service,monkeypatch,role,plan):
    activate(monkeypatch)
    c,uid=member(service,'checkout@example.test',role)
    assert 'action="/billing/checkout"' in html(c,'/plans')
    assert plan+' 결제하기' in html(c,'/plans')
    code=SUB[role,plan]
    assert post(c,'/billing/checkout',role='advertiser' if role=='reviewer' else 'reviewer',plan=plan).status_code==400
    assert c.post('/billing/checkout',data={'role':role,'plan':plan}).status_code==403
    ref=checkout_redirect(post(c,'/billing/checkout',role=role,plan=plan,amount=1),code)
    assert checkout_redirect(post(c,'/billing/checkout',role=role,plan=plan),code)==ref
    with service.db() as db:
        row=db.execute('SELECT * FROM v07_orders WHERE uid=?',(uid,)).fetchone()
        assert (row['id'],row['amount'],row['status'])==(ref,PRODUCTS[code][3],'pending')
        assert db.execute('SELECT COUNT(*) AS n FROM v07_orders WHERE uid=?',(uid,)).fetchone()['n']==1
        assert db.execute('SELECT plan FROM users WHERE id=?',(uid,)).fetchone()['plan']=='FREE'
    assert '결제 이어서 진행' in html(c,'/plans')
    assert '그로블 주문조회' in html(c,'/billing')
    assert signed(service.app.test_client(),event(code,ref)).get_json()['status']=='processed'
    assert '구독 이용 중' in html(c,'/billing')
    assert '기존 구독·신청 관리' in html(c,'/plans')
    assert post(c,'/billing/checkout',role=role,plan=plan).status_code==400


@pytest.mark.parametrize('role,plan,days',ADS)
def test_ad_to_checkout(service,monkeypatch,role,plan,days):
    activate(monkeypatch)
    c,uid=member(service,'advert@example.test',role,plan)
    code=ADS[role,plan,days];price=PRODUCTS[code][3]
    body=html(c,'/ads?category=뷰티')
    assert f'{price:,}원' in body and '광고 신청 및 결제' in body
    values=dict(action='checkout',role=role,plan=plan,category='뷰티',days=days,starts=s.today(),price=1)
    ref=checkout_redirect(post(c,'/ads',**values),code)
    assert checkout_redirect(post(c,'/ads',**values),code)==ref
    with service.db() as db:
        row=db.execute('SELECT * FROM v05_ads WHERE uid=?',(uid,)).fetchone()
        assert (row['price'],row['status'])==(price,'pending')
        assert db.execute('SELECT COUNT(*) AS n FROM v05_ads WHERE uid=?',(uid,)).fetchone()['n']==1
    assert checkout_redirect(post(c,'/billing/ad-checkout',id=row['id']),code)==ref
    assert signed(service.app.test_client(),event(code,ref,'payment.completed')).get_json()['status']=='processed'
    assert '결제번호 m1' in html(c,'/ads')
    assert '결제번호 m1' in html(c,'/billing')
    assert post(c,'/billing/ad-checkout',id=row['id']).status_code==400


def test_disabled_and_private_profile(service,monkeypatch):
    activate(monkeypatch)
    c,uid=member(service,'private@example.test','reviewer','FREE',public=0)
    values=dict(action='checkout',role='reviewer',plan='FREE',category='뷰티',days=5,starts=s.today())
    assert '공개 프로필 설정' in html(c,'/ads')
    assert post(c,'/ads',**values).status_code==400
    assert post(c,'/profile',next='/ads',public='1',category='뷰티',visitors='0').location=='/ads'
    monkeypatch.setenv('GROBLE_PAYMENTS_ENABLED','0')
    assert '결제 준비 중' in html(c,'/plans')
    assert '결제 준비 중' in html(c,'/ads')
    assert post(c,'/billing/checkout',role='reviewer',plan='PRO').status_code==503
    assert post(c,'/ads',**values).status_code==503
    with service.db() as db:
        assert db.execute('SELECT COUNT(*) AS n FROM v07_orders WHERE uid=?',(uid,)).fetchone()['n']==0
        assert db.execute('SELECT COUNT(*) AS n FROM v05_ads WHERE uid=?',(uid,)).fetchone()['n']==0
    monkeypatch.setenv('GROBLE_PAYMENTS_ENABLED','1')
    checkout_redirect(post(c,'/ads',**values),ADS['reviewer','FREE',5])


def test_login_and_registration_return(service):
    c=service.app.test_client()
    assert 'value="/ads"' in html(c,'/register?role=advertiser&next=/ads')
    res=post(c,'/register',name='구매자',email='return@example.test',password='testpass123',role='advertiser',business='테스트 업체',industry='뷰티',next='/ads')
    assert res.status_code==302 and urlsplit(res.location).path=='/login'
    assert parse_qs(urlsplit(res.location).query)['next']==['/ads']
    assert 'value="/ads"' in html(c,res.location)
    res=post(c,'/login',email='return@example.test',password='testpass123',next='/ads')
    assert res.status_code==302 and res.location=='/'
    assert c.get('/ads').status_code==200
    c.get('/logout');c.get('/login')
    assert post(c,'/login',email='return@example.test',password='testpass123',next='//malicious.example').location=='/'


def test_payment_and_support_isolation(service,monkeypatch):
    activate(monkeypatch)
    c,uid=member(service,'owner@example.test','reviewer')
    other,_=member(service,'other@example.test','reviewer')
    ref=checkout_redirect(post(c,'/billing/checkout',role='reviewer',plan='PRO'),SUB['reviewer','PRO'])
    assert signed(service.app.test_client(),event(SUB['reviewer','PRO'],ref,merchant='private-payment-id')).get_json()['status']=='processed'
    assert 'private-payment-id' in html(c,'/billing')
    assert 'private-payment-id' not in html(other,'/billing')
    assert ref not in html(other,'/billing')
    assert '<option selected>결제·환불</option>' in html(c,'/support?topic=payment')
    assert other.get('/admin/payment-events').status_code==403
    admin,_=member(service,'admin@example.test','reviewer')
    assert 'private-payment-id' in html(admin,'/admin/payment-events')
