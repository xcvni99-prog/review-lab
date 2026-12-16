import pytest
from test_v05_policy_store import db, member
import v10_support as s

@pytest.fixture
def support_db(db):
    member(db,1);member(db,2,'advertiser');member(db,3,'advertiser');s.migrate(db);s.migrate(db);return db

def test_owner_isolation_and_reply(support_db):
    c=support_db;ident=s.create(c,1,'결제·환불','주문 확인')
    assert len(s.own(c,1))==1 and not s.own(c,2)
    s.answer(c,3,ident,'확인 완료')
    assert s.own(c,1)[0]['answer']=='확인 완료'
    assert s.own(c,1)[0]['status']=='closed'
    with pytest.raises(ValueError):s.answer(c,3,ident,'재답변')
    assert not s.own(c,2)
    assert s.create(c,1,'결제·환불','주문 확인')!=ident

@pytest.mark.parametrize('topic,message',[('bad','hello'),('기타',' '),('기타','x'*2001)])
def test_invalid(support_db,topic,message):
    with pytest.raises(ValueError):s.create(support_db,1,topic,message)
    assert not s.own(support_db,1)

def test_limit_and_duplicate(support_db):
    c=support_db;ident=s.create(c,1,'기타','same')
    with pytest.raises(ValueError):s.create(c,1,'기타','same')
    for i in range(9):s.create(c,1,'기타',str(i))
    with pytest.raises(ValueError):s.create(c,1,'기타','extra')
    s.answer(c,3,ident,'done');s.create(c,1,'기타','extra')
    assert len(s.own(c,1))==11
