import hashlib,hmac,json,time
from datetime import date, timedelta
from urllib.parse import urlsplit,parse_qs
from test_app import service
from test_v05_web import member,post,html
from test_payment_bridge import event
import v05_store as s

def signed(client,e,secret='test-secret',delivery='d1'):
    raw=json.dumps(e).encode();ts=str(int(time.time()));sig=hmac.new(secret.encode(),ts.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    return client.post('/api/webhooks/groble',data=raw,headers={'Content-Type':'application/json','X-Groble-Timestamp':ts,'X-Groble-Signature':sig,'X-Groble-Idempotency-Key':delivery})

def test_signed_checkout_lifecycle(service,monkeypatch):
    monkeypatch.setenv('GROBLE_WEBHOOK_SECRET','test-secret');monkeypatch.setenv('GROBLE_PAYMENTS_ENABLED','1')
    c,uid=member(service,'pay@example.test','reviewer');assert post(c,'/billing/order',plan='PRO').status_code==302
    with service.db() as db:r=db.execute('SELECT id FROM v07_orders WHERE uid=?',(uid,)).fetchone();ref=r['id']
    assert 'CkgkEY?ref='+ref in html(c,'/billing')
    guest=service.app.test_client();e=event('CkgkEY',ref)
    assert signed(guest,e,'bad').status_code==401
    assert guest.post('/api/webhooks/groble',json=e).status_code==401
    assert signed(guest,e).get_json()['status']=='processed';assert signed(guest,e).get_json()['status']=='duplicate'
    with service.db() as db:assert db.execute('SELECT plan FROM users WHERE id=?',(uid,)).fetchone()['plan']=='PRO'
    assert post(c,'/billing/order',plan='PREMIUM').status_code==400
    assert c.get('/admin/payment-events').status_code==403
    admin,aid=member(service,'admin@example.test','advertiser');assert '상품별 결제와 환불' in html(admin,'/admin/payment-events')
    assert signed(guest,event('CkgkEY',ref,'subscription.terminated',i=2,termination={'terminatedAt':s.stamp()}),delivery='d2').get_json()['status']=='processed'
    with service.db() as db:assert db.execute('SELECT plan FROM users WHERE id=?',(uid,)).fetchone()['plan']=='FREE'

def test_ad_checkout_gate_and_signed_payment(service,monkeypatch):
    monkeypatch.setenv('GROBLE_WEBHOOK_SECRET','test-secret');monkeypatch.delenv('GROBLE_PAYMENTS_ENABLED',raising=False)
    c,uid=member(service,'ads@example.test','reviewer','PRO');other,_=member(service,'other@example.test','reviewer')
    with service.db() as db:aid=s.request_ad(db,uid,'뷰티',7,(date.fromisoformat(s.today())+timedelta(days=1)).isoformat())
    assert post(c,'/billing/ad-checkout',id=aid).status_code==503
    monkeypatch.setenv('GROBLE_PAYMENTS_ENABLED','1')
    assert post(other,'/billing/ad-checkout',id=aid).status_code==400
    assert c.post('/billing/ad-checkout',data={'id':aid}).status_code==403
    res=post(c,'/billing/ad-checkout',id=aid);assert res.status_code==303
    url=urlsplit(res.location);assert url.path=='/payment/U8snxn';ref=parse_qs(url.query)['ref'][0]
    assert signed(service.app.test_client(),event('U8snxn',ref,'payment.completed')).get_json()['status']=='processed'
    with service.db() as db:assert db.execute('SELECT status FROM v05_ads WHERE id=?',(aid,)).fetchone()['status']=='active'

def test_probe_read_only(service,monkeypatch):
    monkeypatch.setenv('GROBLE_WEBHOOK_SECRET','test-secret');monkeypatch.delenv('GROBLE_PAYMENTS_ENABLED',raising=False)
    client=service.app.test_client();e={'type':'review_lab.integration_probe','id':'probe_test'}
    assert signed(client,e,'bad').status_code==401
    assert signed(client,e).get_json()=={'status':'probe_ok','payments_enabled':False}
    with service.db() as db:assert db.execute('SELECT COUNT(*) AS n FROM rl_payments').fetchone()['n']==0
