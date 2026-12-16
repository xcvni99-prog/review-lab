import pytest
from test_v05_policy_store import db,member
import v07_store
import v121_members as m
import v05_store as s

@pytest.fixture
def prepared(db):
    v07_store.migrate(db)
    return db

def test_owner_requires_existing_admin_permission(prepared):
    c=prepared;uid=member(c,1,'advertiser');c.execute('UPDATE users SET email=? WHERE id=?',(m.OWNER_EMAIL,uid))
    u=s.one(c,'SELECT * FROM users WHERE id=?',(uid,));m.ensure_owner(c,u,lambda u:False)
    assert s.one(c,'SELECT plan FROM users WHERE id=?',(uid,))['plan']=='FREE'
    m.ensure_owner(c,u,lambda u:True)
    assert s.one(c,'SELECT plan FROM users WHERE id=?',(uid,))['plan']=='PREMIUM'
    assert s.one(c,'SELECT plan FROM rl_manual_plans WHERE uid=?',(uid,))['plan']=='PREMIUM'
    assert not s.one(c,'SELECT * FROM v07_subscriptions WHERE uid=?',(uid,))

@pytest.mark.parametrize('plan',['FREE','PRO','PREMIUM'])
def test_grant(prepared,plan):
    c=prepared;member(c,1);member(c,2)
    assert m.set_grant(c,1,plan)==plan
    assert s.one(c,'SELECT plan FROM users WHERE id=2')['plan']=='FREE'

def test_paid_subscription_preserved(prepared):
    c=prepared;member(c,1)
    c.execute('INSERT INTO v07_subscriptions VALUES(?,?,?,?)',(1,'PREMIUM','2099-01-01','test'))
    assert m.set_grant(c,1,'FREE')=='PREMIUM'
    assert s.one(c,'SELECT plan FROM rl_manual_plans WHERE uid=1')['plan']=='FREE'
    assert s.one(c,'SELECT source FROM v07_subscriptions WHERE uid=1')['source']=='test'

def test_invalid_grant(prepared):
    with pytest.raises(ValueError):m.set_grant(prepared,999,'PRO')
    with pytest.raises(ValueError):m.set_grant(prepared,999,'ADMIN')
