import hashlib,hmac,time
from datetime import date,timedelta,datetime
import pytest
from test_v07_store import db,base_db
import payment_bridge as b
import payment_catalog as cat
import v07_store as v
import v05_store as s
import v05_policy as p

@pytest.fixture
def ledger(db):
    b.migrate(db);b.migrate(db);return db

def event(code,ref,kind='subscription_payment.completed',i=1,merchant=None,**kw):
    role,plan,days,price=cat.PRODUCTS[code];now=datetime.now(p.KST);nextday=(now.date()+timedelta(days=30+i)).isoformat()
    o={'merchantUid':merchant or 'm'+str(i),'sellerReference':ref,'content':{'id':code,'paymentType':'ONE_TIME' if days else 'SUBSCRIPTION'},'pricing':{'currency':'KRW','finalAmount':price},'subscription':{'activatedAt':now.replace(hour=0,minute=0,second=0,microsecond=0).isoformat(),'status':'ACTIVE','billingCycleMonths':1,'nextBillingDate':nextday}}
    o.update(kw);return {'id':'evt'+str(i),'type':kind,'occurredAt':now.isoformat(),'data':{'object':o}}

def test_catalog():
    assert len(cat.PRODUCTS)==25 and len(cat.ADS)==21 and len(cat.SUB)==4
    assert cat.PRODUCTS['tid2Uh']==('reviewer','PRO',5,24300)
    assert cat.PRODUCTS['uzkEdR']==('advertiser','PREMIUM',30,151100)
    for code in cat.PRODUCTS:assert code in cat.link(code,'rl_sub_test')

def test_signature():
    raw=b'{}';ts=str(int(time.time()));sig=hmac.new(b'test',ts.encode()+b'.'+raw,hashlib.sha256).hexdigest();h={'X-Groble-Timestamp':ts,'X-Groble-Signature':sig}
    assert b.verify(h,raw,'test');assert not b.verify(h,b'[]','test');assert not b.verify(h,raw,'bad')

@pytest.mark.parametrize('role,uid,plan',[('reviewer',1,'PRO'),('reviewer',1,'PREMIUM'),('advertiser',2,'PRO'),('advertiser',2,'PREMIUM')])
def test_sub(ledger,role,uid,plan):
    ref=v.order(ledger,uid,plan);code=cat.SUB[role,plan];e=event(code,ref)
    assert b.process(ledger,e,'d1')=='processed';assert b.process(ledger,e,'d1')=='duplicate'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=?',(uid,))['plan']==plan
    assert b.process(ledger,event(code,ref,i=2),'d2')=='processed'
    assert s.count(ledger,'SELECT COUNT(*) AS n FROM rl_payments')==2
    with pytest.raises(ValueError):v.order(ledger,uid,plan)
    assert b.process(ledger,event(code,ref,'subscription.cancel_requested',i=3),'d3')=='processed'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=?',(uid,))['plan']==plan
    assert b.process(ledger,event(code,ref,'subscription.terminated',i=4,termination={'terminatedAt':s.stamp()}),'d4')=='processed'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=?',(uid,))['plan']=='FREE'

def test_wrong_amount_and_product(ledger):
    ref=v.order(ledger,1,'PRO');assert b.process(ledger,event('CkgkEY',ref,pricing={'currency':'KRW','finalAmount':1}),'d1')=='review'
    assert b.process(ledger,event('BEyLKG',ref,i=2),'d2')=='review'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=1')['plan']=='FREE'

def test_ad_refund(ledger):
    aid=s.request_ad(ledger,1,'뷰티',5,s.today());ref=b.ad_link(ledger,1,aid).split('ref=')[1]
    with pytest.raises(ValueError):b.ad_link(ledger,2,aid)
    assert b.process(ledger,event('ztWead',ref,'payment.completed'),'d1')=='processed'
    assert s.one(ledger,'SELECT status FROM v05_ads WHERE id=?',(aid,))['status']=='active'
    refund={'amount':25000,'currency':'KRW','refundedAt':s.stamp()}
    e=event('ztWead','','payment.refunded',2,merchant='m1',refund=refund)
    assert b.process(ledger,e,'d2')=='review';assert b.process(ledger,e,'d2')=='duplicate'
    assert b.process(ledger,event('ztWead','','payment.refunded',3,merchant='m1',refund=refund),'d3')=='duplicate'
    assert s.one(ledger,'SELECT status FROM v05_ads WHERE id=?',(aid,))['status']=='stopped'

def test_manual_grant_preserved(ledger):
    ledger.execute("UPDATE users SET plan='PREMIUM' WHERE id=1")
    ref=v.order(ledger,1,'PRO');assert b.process(ledger,event('CkgkEY',ref),'d1')=='processed'
    assert b.process(ledger,event('CkgkEY',ref,'subscription.terminated',2,termination={'terminatedAt':s.stamp()}),'d2')=='processed'
    assert s.one(ledger,'SELECT plan FROM users WHERE id=1')['plan']=='PREMIUM'

def test_retry_grace_and_renewal(ledger):
    ref=v.order(ledger,1,'PRO');assert b.process(ledger,event('CkgkEY',ref),'d1')=='processed'
    ledger.execute('UPDATE v07_subscriptions SET expires=? WHERE uid=1',(s.today(),))
    until=(datetime.now(p.KST)+timedelta(days=2)).isoformat()
    assert b.process(ledger,event('CkgkEY',ref,'subscription_payment.failed',2,failure={'isFinal':False,'nextRetryAt':until}),'d2')=='processed'
    v.expire(ledger,1);assert s.one(ledger,'SELECT plan FROM users WHERE id=1')['plan']=='PRO'
    assert b.process(ledger,event('CkgkEY',ref,i=3),'d3')=='processed'
    assert not s.one(ledger,'SELECT ref FROM rl_subscription_grace WHERE ref=?',(ref,))

def test_final_failure_grace_expiry(ledger):
    ref=v.order(ledger,1,'PRO');b.process(ledger,event('CkgkEY',ref),'d1')
    until=(datetime.now(p.KST)+timedelta(days=1)).isoformat()
    b.process(ledger,event('CkgkEY',ref,'subscription_payment.failed',2,failure={'isFinal':True,'gracePeriodEndsAt':until}),'d2')
    ledger.execute('UPDATE v07_subscriptions SET expires=?',(s.today(),));ledger.execute('UPDATE rl_subscription_grace SET until_ts=?',(time.time()-1,));v.expire(ledger,1)
    assert s.one(ledger,'SELECT plan FROM users WHERE id=1')['plan']=='FREE'

def test_test_event_does_not_grant(ledger):
    ref=v.order(ledger,1,'PRO');e=event('CkgkEY',ref);e['id']='evt_test_123'
    assert b.process(ledger,e,'test-delivery')=='ignored';assert s.count(ledger,'SELECT COUNT(*) AS n FROM rl_payments')==0

@pytest.mark.parametrize('code,role,plan,days,price',[
 ('CkgkEY','reviewer','PRO',0,8900),('LAr6JS','reviewer','PREMIUM',0,10900),('BEyLKG','advertiser','PRO',0,9900),('kWBMFx','advertiser','PREMIUM',0,11900),
 ('ztWead','reviewer','FREE',5,25000),('MRJ5ub','reviewer','FREE',7,33000),('R56izG','reviewer','FREE',14,63000),('yTXGZ7','reviewer','FREE',30,129000),
 ('tid2Uh','reviewer','PRO',5,24300),('U8snxn','reviewer','PRO',7,32000),('FvK5YD','reviewer','PRO',14,61100),('gBQvTv','reviewer','PRO',30,125100),
 ('f42Hge','reviewer','PREMIUM',5,23800),('pxHT39','reviewer','PREMIUM',7,31400),('daFhsY','reviewer','PREMIUM',14,59900),('x79VcK','reviewer','PREMIUM',30,122600),
 ('ejzkiv','advertiser','FREE',7,42000),('YHDqAz','advertiser','FREE',14,79000),('Sgjpy5','advertiser','FREE',30,159000),
 ('vsVgHN','advertiser','PRO',7,40700),('R56GzG','advertiser','PRO',14,76600),('aUvVpJ','advertiser','PRO',30,154200),
 ('kWBfFx','advertiser','PREMIUM',7,39900),('hrN7ft','advertiser','PREMIUM',14,75100),('uzkEdR','advertiser','PREMIUM',30,151100)])
def test_approved_catalog_exact(code,role,plan,days,price):
    assert cat.PRODUCTS[code]==(role,plan,days,price)
    assert (cat.ADS[role,plan,days] if days else cat.SUB[role,plan])==code
    from urllib.parse import urlsplit,parse_qs
    url=urlsplit(cat.link(code,'rl_test_ref'))
    assert (url.scheme,url.netloc,url.path)==('https','www.groble.im','/payment/'+code)
    assert parse_qs(url.query)=={'ref':['rl_test_ref']}
