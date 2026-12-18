"""Checkout integration using real SQLite transactions, without any external charge."""
from datetime import date, timedelta
from urllib.parse import urlsplit, parse_qs
import pytest
from test_payment_bridge import ledger, event, db, base_db
from payment_catalog import SUB, ADS, PRODUCTS
import payment_checkout as checkout
import payment_bridge as bridge
import v05_store as s
import v07_store as v


def ref_and_product(url):
    u = urlsplit(url)
    assert u.scheme == 'https' and u.netloc == 'www.groble.im'
    return u.path.rsplit('/', 1)[1], parse_qs(u.query)['ref'][0]


@pytest.mark.parametrize('role,plan', SUB)
def test_subscription_all_products(ledger, role, plan):
    uid = 1 if role == 'reviewer' else 2
    url = checkout.subscription_link(ledger, uid, role, plan)
    code, ref = ref_and_product(url)
    assert code == SUB[role,plan]
    assert checkout.subscription_link(ledger,uid,role,plan) == url
    row = s.one(ledger,'SELECT * FROM v07_orders WHERE id=?',(ref,))
    assert (row['uid'],row['plan'],row['amount'],row['status']) == (uid,plan,PRODUCTS[code][3],'pending')
    assert s.one(ledger,'SELECT plan FROM users WHERE id=?',(uid,))['plan']=='FREE'
    assert s.count(ledger,'SELECT COUNT(*) AS n FROM v07_orders WHERE uid=?',(uid,)) == 1
    with pytest.raises(ValueError):checkout.subscription_link(ledger,uid,role,'PREMIUM' if plan=='PRO' else 'PRO')
    other = 2 if uid==1 else 1
    with pytest.raises(ValueError):checkout.subscription_link(ledger,other,role,plan)
    first=event(code,ref)
    assert bridge.process(ledger,first,'first')=='processed'
    assert bridge.process(ledger,first,'first')=='duplicate'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=?',(uid,))['plan']==plan
    with pytest.raises(ValueError):checkout.subscription_link(ledger,uid,role,plan)
    assert bridge.process(ledger,event(code,ref,i=2),'renew')=='processed'
    assert s.count(ledger,'SELECT COUNT(*) AS n FROM rl_payments WHERE ref=?',(ref,))==2
    assert bridge.process(ledger,event(code,ref,'subscription.cancel_requested',i=3),'cancel')=='processed'
    assert checkout.subscription_state(ledger,uid)['recurring']['status']=='cancel_requested'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=?',(uid,))['plan']==plan
    assert bridge.process(ledger,event(code,ref,'subscription.terminated',i=4,termination={'terminatedAt':s.stamp()}),'terminate')=='processed'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=?',(uid,))['plan']=='FREE'
    assert not checkout.subscription_state(ledger,uid)['blocked']


@pytest.mark.parametrize('role,plan,days', ADS)
def test_ad_all_products(ledger,role,plan,days):
    uid=1 if role=='reviewer' else 2
    ledger.execute('UPDATE users SET plan=?,public=1 WHERE id=?',(plan,uid))
    url=checkout.ad_checkout(ledger,uid,role,plan,'뷰티',days,s.today())
    code,ref=ref_and_product(url)
    assert code==ADS[role,plan,days]
    assert checkout.ad_checkout(ledger,uid,role,plan,'뷰티',days,s.today())==url
    row=s.one(ledger,'SELECT a.* FROM v05_ads a JOIN rl_ad_refs r ON a.id=r.aid WHERE r.ref=?',(ref,))
    aid=row['id'];price=PRODUCTS[code][3]
    assert (row['uid'],row['price'],row['status'],row['paid_at'])==(uid,price,'pending','')
    assert s.count(ledger,'SELECT COUNT(*) AS n FROM v05_ads WHERE uid=?',(uid,))==1
    with pytest.raises(ValueError):bridge.ad_link(ledger,2 if uid==1 else 1,aid)
    first=event(code,ref,'payment.completed')
    assert bridge.process(ledger,first,'first')=='processed'
    assert bridge.process(ledger,first,'first')=='duplicate'
    assert s.one(ledger,'SELECT status FROM v05_ads WHERE id=?',(aid,))['status']=='active'
    with pytest.raises(ValueError):checkout.ad_checkout(ledger,uid,role,plan,'뷰티',days,s.today())
    # Cumulative partial refund and final refund are separate events.
    partial=price//2
    assert bridge.process(ledger,event(code,ref,'payment.refunded',i=2,merchant='m1',refund={'currency':'KRW','amount':partial,'refundedAt':s.stamp()}),'partial')=='review'
    assert s.one(ledger,'SELECT status FROM v05_ads WHERE id=?',(aid,))['status']=='active'
    from datetime import datetime
    import v05_policy as policy
    ts=(datetime.now(policy.KST)+timedelta(seconds=1)).isoformat()
    assert bridge.process(ledger,event(code,ref,'payment.refunded',i=3,merchant='m1',refund={'currency':'KRW','amount':price-partial,'refundedAt':ts}),'final')=='review'
    assert s.one(ledger,'SELECT status FROM v05_ads WHERE id=?',(aid,))['status']=='stopped'
    assert s.one(ledger,'SELECT refunded FROM rl_payments WHERE merchant=?',('m1',))['refunded']==price


@pytest.mark.parametrize('value,expected', [(None,'/'),('','/'),('/plans','/plans'),('/ads','/ads'),('/billing','/billing'),('/support','/support'),('/profile','/profile'),('//bad.example','/'),('https://bad.example','/'),('/admin/billing','/'),('/ads?x=1','/'),('/\\bad.example','/')])
def test_safe_return(value,expected):
    assert checkout.safe_return(value)==expected
    assert 'bad.example' not in checkout.auth_url('/login',value)


def test_gate(monkeypatch):
    monkeypatch.delenv('GROBLE_WEBHOOK_SECRET',raising=False)
    monkeypatch.setenv('GROBLE_PAYMENTS_ENABLED','1')
    assert not checkout.enabled()
    monkeypatch.setenv('GROBLE_WEBHOOK_SECRET','test-secret')
    assert checkout.enabled()
    monkeypatch.setenv('GROBLE_PAYMENTS_ENABLED','0')
    assert not checkout.enabled()


def test_subscription_pending_mismatch_and_cancel(ledger):
    code,ref=ref_and_product(checkout.subscription_link(ledger,1,'reviewer','PRO'))
    ledger.execute('UPDATE v07_orders SET amount=1 WHERE id=?',(ref,))
    with pytest.raises(ValueError):checkout.subscription_link(ledger,1,'reviewer','PRO')
    with pytest.raises(ValueError):checkout.subscription_link(ledger,1,'advertiser','PRO')
    v.cancel(ledger,2,ref)
    assert s.one(ledger,'SELECT status FROM v07_orders WHERE id=?',(ref,))['status']=='pending'
    v.cancel(ledger,1,ref)
    newcode,newref=ref_and_product(checkout.subscription_link(ledger,1,'reviewer','PREMIUM'))
    assert newcode==SUB['reviewer','PREMIUM'] and ref!=newref
    assert bridge.process(ledger,event(code,ref),'late')=='review'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=1')['plan']=='FREE'


@pytest.mark.parametrize('case',['private','wrong_role','wrong_plan','wrong_days','wrong_category','past','bad_date','overflow'])
def test_ad_invalid_request(ledger,case):
    role,plan,cat,days,starts='reviewer','FREE','뷰티',5,s.today()
    if case=='private':ledger.execute('UPDATE users SET public=0 WHERE id=1')
    elif case=='wrong_role':role,days='advertiser',7
    elif case=='wrong_plan':plan='PREMIUM'
    elif case=='wrong_days':days=9
    elif case=='wrong_category':cat='없는카테고리'
    elif case=='past':starts=(date.fromisoformat(s.today())-timedelta(days=1)).isoformat()
    elif case=='bad_date':starts='invalid'
    elif case=='overflow':starts='9999-12-31'
    with pytest.raises(ValueError):checkout.ad_checkout(ledger,1,role,plan,cat,days,starts)
    assert s.count(ledger,'SELECT COUNT(*) AS n FROM v05_ads')==0
    assert s.count(ledger,'SELECT COUNT(*) AS n FROM rl_ad_refs')==0


def test_ad_recheck_plan_public_and_capacity(ledger):
    ledger.execute("INSERT INTO ad191_cap VALUES('advertiser','뷰티',1)")
    code,ref=ref_and_product(checkout.ad_checkout(ledger,2,'advertiser','FREE','뷰티',7,s.today()))
    aid=s.one(ledger,'SELECT aid FROM rl_ad_refs WHERE ref=?',(ref,))['aid']
    ledger.execute("UPDATE users SET plan='PRO' WHERE id=2")
    with pytest.raises(ValueError):bridge.ad_link(ledger,2,aid)
    ledger.execute("UPDATE users SET plan='FREE',public=0 WHERE id=2")
    with pytest.raises(ValueError):bridge.ad_link(ledger,2,aid)
    ledger.execute('UPDATE users SET public=1 WHERE id=2')
    ledger.execute("UPDATE users SET role='advertiser' WHERE id=1")
    with pytest.raises(ValueError):checkout.ad_checkout(ledger,1,'advertiser','FREE','뷰티',7,s.today())
    assert ref_and_product(bridge.ad_link(ledger,2,aid))==(code,ref)
