import pytest
from datetime import date
from test_v05_policy_store import db as base_db, member
import v05_store as s
import v06_store as c6
import v07_store as v
@pytest.fixture
def db(base_db):
    c6.migrate(base_db);v.migrate(base_db);v.migrate(base_db)
    member(base_db,1,'reviewer');member(base_db,2,'advertiser');return base_db
@pytest.mark.parametrize('uid,plan,amount',[(1,'PRO',8900),(1,'PREMIUM',10900),(2,'PRO',9900),(2,'PREMIUM',11900)])
def test_order(db,uid,plan,amount):
    oid=v.order(db,uid,plan);assert s.one(db,'SELECT amount FROM v07_orders WHERE id=?',(oid,))['amount']==amount
    assert s.one(db,'SELECT plan FROM users WHERE id=?',(uid,))['plan']=='FREE'
    with pytest.raises(ValueError):v.confirm(db,oid,'receipt',amount-1)
    v.confirm(db,oid,'receipt',amount);v.confirm(db,oid,'receipt',amount)
    assert s.one(db,'SELECT plan FROM users WHERE id=?',(uid,))['plan']==plan
    assert s.one(db,'SELECT expires FROM v07_subscriptions WHERE uid=?',(uid,))['expires']==v.next_month(date.fromisoformat(s.today())).isoformat()
def test_expiry_preserves_legacy(db):
    oid=v.order(db,1,'PRO');v.confirm(db,oid,'r',8900)
    db.execute('UPDATE v07_subscriptions SET expires=?',(s.today(),));db.execute("UPDATE users SET plan='PREMIUM' WHERE id=2");v.expire(db)
    assert [x['plan'] for x in db.execute('SELECT plan FROM users ORDER BY id')]==['FREE','PREMIUM']
def test_duplicate_receipt(db):
    a=v.order(db,1,'PRO');v.confirm(db,a,'r',8900);b=v.order(db,2,'PRO')
    with pytest.raises(ValueError):v.confirm(db,b,'r',9900)
def test_cancel_isolation(db):
    a=v.order(db,1,'PRO');v.cancel(db,2,a)
    with pytest.raises(ValueError):v.order(db,1,'PREMIUM')
    v.cancel(db,1,a)
    with pytest.raises(ValueError):v.confirm(db,a,'r',8900)
def test_views(db):
    v.view(db,1,2);v.view(db,1,2);v.view(db,1,1)
    assert s.count(db,'SELECT COUNT(*) AS n FROM v07_views')==1
    db.execute('UPDATE users SET public=0 WHERE id=1');v.view(db,2,1)
    assert s.count(db,'SELECT COUNT(*) AS n FROM v07_views')==1
def test_report(db):
    v.report(db,1,2,'신고')
    with pytest.raises(ValueError):v.report(db,1,2,'중복')
    with pytest.raises(ValueError):v.report(db,1,1,'자신')
def test_reward(db):
    j=db.execute("INSERT INTO v06_jobs(advertiser,reviewer,title,reward,status,created) VALUES(2,1,'test',5000,'completed',?) RETURNING id",(s.stamp(),)).fetchone()['id']
    with pytest.raises(ValueError):v.reward(db,2,j)
    v.reward(db,1,j);v.reward(db,1,j);assert v.stats(db,1)[0]['received']==5000
    assert s.count(db,'SELECT COUNT(*) AS n FROM v07_rewards')==1
def test_month_end():assert v.next_month(date(2028,1,31))==date(2028,2,29)
