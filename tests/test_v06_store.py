"""V0.6 business rules, run without Flask as well as in CI."""
import pytest
from datetime import date,timedelta
from test_v05_policy_store import db as base_db, member, campaign_values, meta
import v05_store as s
import v06_store as v

@pytest.fixture
def db(base_db):
    v.migrate(base_db);v.migrate(base_db)
    return base_db

def setup(c,ap='PRO',rp='PRO'):
    member(c,1,'advertiser',ap);member(c,2,'reviewer',rp);member(c,3,'advertiser','FREE');return 1,2

def due():return (date.fromisoformat(s.today())+timedelta(days=7)).isoformat()
def send(c,uid=1,targets=(2,),**kwargs):return v.offer(c,uid,targets,'협업 제목','협업 메시지',12000,due(),'작업 조건',**kwargs)
def accepted(c):
    setup(c);pid=send(c)[0];return v.decide_offer(c,2,pid,'수락')

def test_additive_migration(db):
    setup(db);s.save_profile(db,2,'bio',['뷰티']);v.migrate(db)
    assert v.data(db,2)['topics']==['뷰티'];assert s.count(db,'SELECT COUNT(*) AS n FROM users')==3

@pytest.mark.parametrize('r,c,expected',[
 ({'topics':['뷰티'],'channels':['블로그','틱톡'],'region':'서울','visitors':100},{'category':'뷰티','channel':'틱톡','region':'서울','minimum':100},100),
 ({'topics':['뷰티'],'channels':['블로그'],'region':'서울','visitors':0},{'category':'뷰티','channel':'유튜브','region':'부산','minimum':100},35),
 ({'topics':[],'channels':[]},{'category':'뷰티','channel':'전체','region':'전국','minimum':0},0),
 ({},{'category':'전체','channel':'무관','region':'전국','minimum':0},None),
])
def test_score(r,c,expected):assert v.score(r,c)[0]==expected

def test_recommendations_privacy(db):
    setup(db);member(db,4,'reviewer','FREE');member(db,5,'reviewer','PREMIUM',public=0);member(db,6,'reviewer','PREMIUM')
    s.save_profile(db,2,'bio',['뷰티','패션']);s.save_channel(db,2,'틱톡','https://example.test',100)
    s.save_profile(db,6,'bio',['맛집']);r=v.recommendations(db,{'category':'패션','channel':'틱톡'})
    assert [x['id'] for x in r]==[2,6];assert r[0]['score']==100

@pytest.mark.parametrize('role,plan,permitted',[('reviewer','FREE',False),('reviewer','PRO',True),('reviewer','PREMIUM',True),('advertiser','FREE',True),('advertiser','PRO',True),('advertiser','PREMIUM',True)])
def test_offer_plans(db,role,plan,permitted):
    member(db,1,role,plan);member(db,2,'reviewer' if role=='advertiser' else 'advertiser','PRO')
    if permitted:assert send(db)
    else:
        with pytest.raises(ValueError):send(db)

def test_offer_target_and_duplicate(db):
    setup(db);member(db,4,'reviewer','FREE');member(db,5,'reviewer','PRO',public=0)
    for i in [1,3,4,5]:
        with pytest.raises(ValueError):send(db,targets=(i,))
    send(db)
    with pytest.raises(ValueError):send(db)

def test_monthly_limit_includes_legacy(db):
    setup(db,ap='FREE')
    for _ in range(5):db.execute("INSERT INTO proposals(sender,receiver,message,status) VALUES(1,2,'old','거절')")
    with pytest.raises(ValueError,match='월'):send(db)

@pytest.mark.parametrize('plan,cap',[('FREE',1),('PRO',10),('PREMIUM',30)])
def test_batch_limits(db,plan,cap):
    member(db,1,'advertiser',plan)
    for i in range(2,cap+3):member(db,i,'reviewer','PRO')
    with pytest.raises(ValueError):send(db,targets=tuple(range(2,cap+3)))
    assert s.count(db,'SELECT COUNT(*) AS n FROM proposals')==0
    assert len(send(db,targets=tuple(range(2,cap+2))))==cap

def test_batch_all_or_nothing(db):
    setup(db);member(db,4,'reviewer','FREE')
    with pytest.raises(ValueError):send(db,targets=(2,4))
    assert s.count(db,'SELECT COUNT(*) AS n FROM proposals')==0

def test_offer_participants_and_single_acceptance(db):
    setup(db);pid=send(db)[0]
    for actor in (1,3):
        with pytest.raises(ValueError):v.decide_offer(db,actor,pid,'수락')
    jid=v.decide_offer(db,2,pid,'수락');assert v.job(db,1,jid)['reward']==12000
    with pytest.raises(ValueError):v.decide_offer(db,2,pid,'수락')
    with pytest.raises(ValueError):v.job(db,3,jid)
    assert s.count(db,'SELECT COUNT(*) AS n FROM v06_jobs')==1

@pytest.mark.parametrize('action,actor',[('거절',2),('취소',1)])
def test_offer_close(db,action,actor):
    setup(db);pid=send(db)[0];assert v.decide_offer(db,actor,pid,action) is None
    assert s.one(db,'SELECT status FROM proposals WHERE id=?',(pid,))['status']==action
    assert s.count(db,'SELECT COUNT(*) AS n FROM v06_jobs')==0

def test_full_lifecycle(db):
    j=accepted(db)
    with pytest.raises(ValueError):v.change_job(db,2,j,'complete')
    with pytest.raises(ValueError):v.rate(db,1,j,5,'good')
    v.change_job(db,1,j,'mission',title='미션1');mid=s.one(db,'SELECT id FROM v06_missions')['id'];v.change_job(db,2,j,'check',mid=mid,done=True)
    v.change_job(db,1,j,'due',due=due())
    with pytest.raises(ValueError):v.change_job(db,1,j,'submit',title='x',url='https://example.test',note='')
    v.change_job(db,2,j,'submit',title='1차',url='https://example.test/1',note='first')
    with pytest.raises(ValueError):v.change_job(db,2,j,'revision',note='x')
    v.change_job(db,1,j,'revision',note='수정 요청');assert v.job(db,2,j)['status']=='revision'
    v.change_job(db,2,j,'submit',title='2차',url='https://example.test/2',note='second');v.change_job(db,1,j,'complete')
    assert v.job(db,2,j)['status']=='completed';assert s.count(db,'SELECT COUNT(*) AS n FROM v06_submissions')==2
    v.rate(db,1,j,5,'good');v.rate(db,2,j,4,'great');assert v.stats(db,2)['rating']==5;assert v.stats(db,1)['rating']==4
    with pytest.raises(ValueError):v.rate(db,1,j,1,'duplicate')
    with pytest.raises(ValueError):v.change_job(db,2,j,'submit',title='x',url='https://example.test',note='')

def test_selected_app_sync_and_legacy_preservation(db):
    setup(db);cid=s.add_campaign(db,1,campaign_values(),meta());s.apply(db,2,cid,'legacy');s.decide(db,1,cid,2,'selected')
    v.sync_applications(db,1);v.sync_applications(db,2);assert s.count(db,'SELECT COUNT(*) AS n FROM v06_jobs')==1
    j=s.one(db,'SELECT * FROM v06_jobs')['id'];v.change_job(db,2,j,'submit',title='test',url='https://example.test',note='note');v.change_job(db,1,j,'revision',note='change')
    v.sync_applications(db,2);assert v.job(db,2,j)['status']=='revision'
    v.change_job(db,2,j,'submit',title='test2',url='https://example.test/2',note='note');v.change_job(db,1,j,'complete')
    assert s.one(db,'SELECT status FROM v05_applications')['status']=='completed';assert v.stats(db,2)['completed']==1

def test_legacy_completed_import(db):
    setup(db);cid=s.add_campaign(db,1,campaign_values(),meta());s.apply(db,2,cid,'legacy');s.decide(db,1,cid,2,'selected');db.execute("UPDATE v05_applications SET status='completed',review_title='old',review_url='https://example.test' WHERE cid=?",(cid,))
    assert v.stats(db,2)['completed']==1
    v.sync_applications(db,1);assert v.stats(db,2)['completed']==1;assert s.count(db,'SELECT COUNT(*) AS n FROM v06_submissions')==1

@pytest.mark.parametrize('kind,role,cap',[('keyword','reviewer',10),('template','reviewer',5),('package_reviewer','reviewer',3),('package_advertiser','advertiser',5)])
def test_item_limits(db,kind,role,cap):
    member(db,1,role,'PRO');member(db,2,role,'FREE');member(db,3,role,'PREMIUM')
    for i in range(cap):v.save_item(db,1,kind,str(i))
    with pytest.raises(ValueError):v.save_item(db,1,kind,'too much')
    with pytest.raises(ValueError):v.save_item(db,2,kind,'free')
    for i in range(cap+1):v.save_item(db,3,kind,str(i))

def test_free_mission_and_wrong_role(db):
    setup(db,ap='FREE');pid=send(db)[0];jid=v.decide_offer(db,2,pid,'수락')
    with pytest.raises(ValueError):v.change_job(db,1,jid,'mission',title='no')
    with pytest.raises(ValueError):v.save_item(db,2,'package_advertiser','no')


def test_preferred_reward_and_edit_isolation(db):
    setup(db);v.save_preference(db,2,10000);r=v.data(db,2)
    assert v.score(r,{'reward':20000})[0]==100
    assert v.score(r,{'reward':None})[0]==0
    with pytest.raises(ValueError):v.save_preference(db,1,1000)
    i=v.save_item(db,2,'keyword','old');v.update_item(db,2,i,'keyword','new','',0)
    assert s.one(db,'SELECT title FROM v06_items WHERE id=?',(i,))['title']=='new'
    member(db,4,'reviewer','PRO')
    with pytest.raises(ValueError):v.update_item(db,4,i,'keyword','stolen','',0)


def test_replacing_submission_before_review_keeps_history(db):
    j=accepted(db)
    v.change_job(db,2,j,'submit',title='first',url='https://example.test/1',note='')
    v.change_job(db,2,j,'submit',title='second',url='https://example.test/2',note='')
    assert s.count(db,'SELECT COUNT(*) AS n FROM v06_submissions')==2
    assert v.job(db,2,j)['status']=='submitted'
