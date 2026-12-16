from test_v07_store import db,base_db
import v07_store as v
import v05_store as s

def test_metrics_by_tier(db):
    db.execute("INSERT INTO v06_jobs(advertiser,reviewer,title,reward,status,created) VALUES(2,1,'test',5000,'completed',?)",(s.stamp(),))
    assert v.performance(db,2,v.stats(db,2))=={'total':1,'done':1,'completion':100.0}
    db.execute("UPDATE users SET plan='PREMIUM' WHERE id=2")
    x=v.performance(db,2,v.stats(db,2));assert x['average_reward']==5000 and x['partners']==1 and x['repeat_partners']==0
    assert x['monthly'][0][1]['reward']==5000
