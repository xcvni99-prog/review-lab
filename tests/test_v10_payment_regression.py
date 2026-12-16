"""Simulated provider events only; never initiates a real payment."""
import pytest
from test_payment_bridge import ledger, db, base_db, event
import payment_bridge as bridge
import payment_catalog as catalog
import v05_store as store

@pytest.mark.parametrize('code',list(catalog.ADS.values()))
def test_every_ad_product_lifecycle(ledger,code):
    role,plan,days,price=catalog.PRODUCTS[code]
    uid=1 if role=='reviewer' else 2
    ledger.execute('UPDATE users SET plan=?,public=1 WHERE id=?',(plan,uid))
    aid=store.request_ad(ledger,uid,'뷰티',days,store.today())
    ref=bridge.ad_link(ledger,uid,aid).split('ref=')[1]
    assert bridge.process(ledger,event(code,ref,'payment.completed'),'d1')=='processed'
    assert bridge.process(ledger,event(code,ref,'payment.completed'),'d1')=='duplicate'
    assert store.one(ledger,'SELECT status FROM v05_ads WHERE id=?',(aid,))['status']=='active'
    first=price//2
    refund={'currency':'KRW','amount':first,'refundedAt':'2026-12-15T00:00:00+09:00'}
    assert bridge.process(ledger,event(code,ref,'payment.refunded',2,merchant='m1',refund=refund),'d2')=='review'
    assert store.one(ledger,'SELECT status FROM v05_ads WHERE id=?',(aid,))['status']=='active'
    refund2={'currency':'KRW','amount':price-first,'refundedAt':'2026-12-15T00:01:00+09:00'}
    assert bridge.process(ledger,event(code,ref,'payment.refunded',3,merchant='m1',refund=refund2),'d3')=='review'
    assert store.one(ledger,'SELECT status FROM v05_ads WHERE id=?',(aid,))['status']=='stopped'
    assert store.one(ledger,'SELECT refunded FROM rl_payments WHERE merchant=?',('m1',))['refunded']==price
