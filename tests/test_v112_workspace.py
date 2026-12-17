from datetime import date,timedelta
import pytest
import v112_workspace as w
import v06_store as v
import v07_store as b
import v05_store as s
import v10_support as support
import payment_bridge as bridge
from test_v05_policy_store import db,member,meta,campaign_values

@pytest.fixture
def workspace(db):
    v.migrate(db);b.migrate(db);bridge.migrate(db);support.migrate(db)
    member(db,1,'advertiser');member(db,2);member(db,3,'advertiser');member(db,4)
    for uid,title in [(1,'내 공고'),(3,'다른 공고')]:
        db.execute('INSERT INTO campaigns(owner,title,capacity) VALUES(?,?,?)',(uid,title,2))
    now=s.today();past=(date.fromisoformat(now)-timedelta(days=1)).isoformat()
    db.execute('INSERT INTO v05_campaigns(cid,opens,closes) VALUES(?,?,?)',(1,past,now))
    for a,r,title,state,due,reward in [(1,2,'내 협업','working',past,10000),(1,2,'완료 건','completed',past,20000),(3,4,'타인 비공개','working',past,30000),(1,2,'검토 건','submitted',now,5000)]:
        db.execute('INSERT INTO v06_jobs(advertiser,reviewer,title,status,due,reward,created) VALUES(?,?,?,?,?,?,?)',(a,r,title,state,due,reward,now))
    db.execute('INSERT INTO v07_rewards(jid,confirmed,amount) VALUES(?,?,?)',(2,now,20000))
    return db

@pytest.mark.parametrize('uid',[1,2])
def test_jobs_scope(workspace,uid):
    rows,counts,overdue=w.job_rows(workspace,uid)
    assert len(rows)==3 and counts['completed']==1 and overdue==1
    assert all(r['title']!='타인 비공개' for r in rows)

@pytest.mark.parametrize('state,count',[('working',1),('submitted',1),('completed',1),('overdue',1),('revision',0),('cancelled',0),('',3)])
def test_job_filter(workspace,state,count):
    assert len(w.job_rows(workspace,1,state)[0])==count

def test_job_search_sort(workspace):
    assert [r['title'] for r in w.job_rows(workspace,1,q='검토')[0]]==['검토 건']
    assert [r['reward'] for r in w.job_rows(workspace,1,order='reward')[0]]==[20000,10000,5000]
    assert len(w.job_rows(workspace,1,q="' OR 1=1")[0])==0

def test_campaign_scope_and_counts(workspace):
    workspace.execute("INSERT INTO v05_applications(cid,reviewer,status,created) VALUES(1,2,'selected',?)",(s.today(),))
    workspace.execute("INSERT INTO v05_applications(cid,reviewer,status,created) VALUES(1,4,'cancelled',?)",(s.today(),))
    rows=w.campaign_rows(workspace,1)
    assert len(rows)==1 and rows[0]['title']=='내 공고'
    assert rows[0]['applicants']==rows[0]['selected']==1 and rows[0]['fill']==50
    assert w.campaign_rows(workspace,2)==[]

def test_campaign_dates(workspace):
    assert w.campaign_rows(workspace,1,'2000-01-01')[0]['phase']=='scheduled'
    assert w.campaign_rows(workspace,1,'2099-01-01')[0]['phase']=='closed'
    assert w.campaign_rows(workspace,1)[0]['phase']=='open'

def test_member_summary(workspace):
    workspace.execute("INSERT INTO proposals(sender,receiver,message,status) VALUES(1,2,'test','대기')")
    r=w.member_summary(workspace,2,'reviewer');a=w.member_summary(workspace,1,'advertiser')
    assert r['confirmed']==20000 and a['confirmed'] is None
    assert r['incoming']==a['outgoing']==1 and r['active']==2
    assert w.member_summary(workspace,4,'reviewer')['confirmed']==0

def test_admin_summary(workspace):
    workspace.execute('CREATE TABLE external_campaigns(url TEXT PRIMARY KEY,source TEXT NOT NULL)')
    workspace.execute("INSERT INTO external_campaigns VALUES ('a','서울오빠'),('b','레뷰')")
    a=w.admin_summary(workspace)
    assert a['external']==1
    assert a['members']==4 and a['jobs']==4 and a['campaigns']==2
    assert a['payment_review']==0 and a['reports']==0

@pytest.mark.parametrize('role',['reviewer','advertiser'])
def test_dashboard_template(workspace,role):
    import ast
    from pathlib import Path
    from jinja2 import Environment, StrictUndefined
    root=Path(__file__).resolve().parents[1]
    tree=ast.parse((root/'v112_routes.py').read_text())
    body=next(n.right.value for n in ast.walk(tree) if isinstance(n,ast.BinOp) and isinstance(n.left,ast.Name) and n.left.id=='STYLE' and isinstance(n.right,ast.Constant) and '내 활동 대시보드' in n.right.value)
    uid=2 if role=='reviewer' else 1
    d=w.member_summary(workspace,uid,role)
    html=Environment(autoescape=True,undefined=StrictUndefined).from_string(body).render(u=dict(name='<회원>',role=role,plan='FREE'),d=d,labels=v.LABELS,recent=[])
    assert '&lt;회원&gt;' in html and '타인 비공개' not in html
    assert ('본인 수령 확인 누적 원고료' in html)==(role=='reviewer')
    assert ('/campaign/manage' in html)==(role=='advertiser')

@pytest.mark.parametrize('marker,kind',[('내 캠페인 관리','campaign'),('캠페인 진행 관리','jobs'),('서비스 운영 통계','admin')])
def test_workspace_templates(workspace,marker,kind):
    import ast
    from pathlib import Path
    from jinja2 import Environment,StrictUndefined
    tree=ast.parse((Path(__file__).resolve().parents[1]/'v112_routes.py').read_text())
    candidates=[n.right.value for n in ast.walk(tree) if isinstance(n,ast.BinOp) and isinstance(n.left,ast.Name) and n.left.id=='STYLE' and isinstance(n.right,ast.Constant)]
    body=next(x for x in candidates if '<h1>'+marker+'</h1>' in x)
    labels={**v.LABELS,'open':'모집 중','scheduled':'모집 예정','closed':'모집 마감'}
    if kind=='campaign':
        rows=w.campaign_rows(workspace,1);args=dict(rows=rows,counts=w.groups(rows,'phase',('open','scheduled','closed')),state='',q='')
    elif kind=='jobs':
        rows,counts,overdue=w.job_rows(workspace,1);args=dict(rows=rows,counts=counts,overdue=overdue,state='',q='',order='recent')
    else:
        workspace.execute('CREATE TABLE external_campaigns(url TEXT PRIMARY KEY,source TEXT NOT NULL)');args=dict(d=w.admin_summary(workspace))
    html=Environment(autoescape=True,undefined=StrictUndefined).from_string(body).render(labels=labels,**args)
    assert marker in html and '타인 비공개' not in html
