"""V0.5 unit and database regression tests without a web server."""
import ast
import sqlite3
from pathlib import Path
from datetime import date,datetime,timedelta
import pytest
import v05_policy as p
import v05_store as s

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture
def db(monkeypatch):
    conn=sqlite3.connect(':memory:');conn.row_factory=sqlite3.Row
    tree=ast.parse((ROOT/'app.py').read_text())
    for node in ast.walk(tree):
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SCHEMA' for t in node.targets):conn.executescript(ast.literal_eval(node.value))
    s.migrate(conn)
    # deterministic, current local month for generated campaign rows
    yield conn
    conn.close()

def member(db,uid,role='reviewer',plan='FREE',public=1):
    db.execute('INSERT INTO users(id,email,password,role,plan,name,public) VALUES(?,?,?,?,?,?,?)',(uid,f'{uid}@example.test','fake',role,plan,f'user{uid}',public))
    return uid

def meta(start=None,end=None):
    start=start or s.today();return (start,end or (date.fromisoformat(start)+timedelta(days=30)).isoformat(),'제공 혜택','조건','내용')

def campaign_values(capacity=500):return ('체험단','뷰티','블로그','서울',0,10000,capacity)

def item():return ('포트폴리오','블로그','게시물','뷰티','https://example.test/post','https://example.test/image','작업물')

@pytest.mark.parametrize('role,prices',[('reviewer',(0,8900,10900)),('advertiser',(0,9900,11900))])
def test_subscription(role,prices):assert p.PRICES[role]==prices

@pytest.mark.parametrize('plan,portfolio,campaign,brand,template',[('FREE',3,4,1,0),('PRO',20,30,5,5),('PREMIUM',None,None,None,None)])
def test_limits(plan,portfolio,campaign,brand,template):
    for feature,cap in [('portfolio',portfolio),('campaign',campaign),('brand',brand),('template',template)]:
        assert p.limit(plan,feature)==cap
        if cap is not None:
            assert not p.allowed(plan,feature,cap)
            if cap:assert p.allowed(plan,feature,cap-1)
        else:assert p.allowed(plan,feature,1000000)

@pytest.mark.parametrize('role,days,prices',[
('reviewer',5,(25000,24300,23800)),('reviewer',7,(33000,32000,31400)),('reviewer',14,(63000,61100,59900)),('reviewer',30,(129000,125100,122600)),
('advertiser',7,(42000,40700,39900)),('advertiser',14,(79000,76600,75100)),('advertiser',30,(159000,154200,151100))])
def test_all_ad_prices(role,days,prices):assert tuple(p.ad_price(role,days,plan) for plan in p.PLANS)==prices

@pytest.mark.parametrize('role',['reviewer','advertiser'])
def test_duration_discount_increasing(role):
    ratios=[1-price/(p.AD_DAILY[role]*days) for days,price in p.AD_PRICES[role].items()]
    assert all(a<b for a,b in zip(ratios,ratios[1:]))

def test_permissions():
    assert not p.can_view_portfolio('advertiser','FREE',1,2)
    assert p.can_view_portfolio('advertiser','PRO',1,2)
    assert p.can_view_portfolio('advertiser','PREMIUM',1,2)
    assert not p.can_view_portfolio('reviewer','PREMIUM',1,2)
    assert p.can_view_portfolio('reviewer','FREE',1,1)
    with pytest.raises(ValueError):p.tier('ADMIN')

def test_month_korean_boundary():
    assert p.month_bounds(datetime(2026,12,15,1,tzinfo=p.KST))==('2026-11-30 15:00:00','2026-12-31 15:00:00')
    assert p.month_bounds(datetime(2027,1,1,0,tzinfo=p.KST))==('2026-12-31 15:00:00','2027-01-31 15:00:00')

def test_migration_preserves_old_members_campaigns(db):
    member(db,1,'advertiser');db.execute('INSERT INTO campaigns(owner,title,capacity) VALUES(?,?,?)',(1,'기존 공고',10))
    s.migrate(db);s.migrate(db)
    assert s.one(db,'SELECT title FROM campaigns')['title']=='기존 공고'
    assert s.one(db,'SELECT email FROM users')['email']=='1@example.test'

@pytest.mark.parametrize('plan',p.PLANS)
def test_channels_all_four(db,plan):
    member(db,1,plan=plan)
    s.save_profile(db,1,'소개',['뷰티','패션','뷰티'])
    assert s.categories(s.one(db,'SELECT categories FROM v05_profiles')['categories'])==['뷰티','패션']
    for i,ch in enumerate(p.CHANNELS):s.save_channel(db,1,ch,'https://example.test/'+str(i),i)
    assert s.count(db,'SELECT COUNT(*) AS n FROM v05_channels WHERE uid=1')==4
    s.save_channel(db,1,'틱톡','https://example.test/updated',15)
    assert s.one(db,"SELECT followers FROM v05_channels WHERE channel='틱톡'")['followers']==15
    s.save_channel(db,1,'틱톡','',0)
    assert s.count(db,'SELECT COUNT(*) AS n FROM v05_channels')==3

@pytest.mark.parametrize('plan,cap',[('FREE',3),('PRO',20),('PREMIUM',25)])
def test_portfolio_limit(db,plan,cap):
    member(db,1,plan=plan);member(db,2)
    for _ in range(cap):s.add_portfolio(db,1,item())
    if plan!='PREMIUM':
        with pytest.raises(ValueError,match='한도'):s.add_portfolio(db,1,item())
    else:s.add_portfolio(db,1,item());cap+=1
    assert s.count(db,'SELECT COUNT(*) AS n FROM v05_portfolio WHERE uid=1')==cap
    s.add_portfolio(db,2,item());assert s.count(db,'SELECT COUNT(*) AS n FROM v05_portfolio WHERE uid=2')==1

@pytest.mark.parametrize('plan,cap',[('FREE',4),('PRO',30),('PREMIUM',35)])
def test_campaign_monthly_limit_unlimited_capacity(db,plan,cap):
    member(db,1,'advertiser',plan)
    for _ in range(cap):s.add_campaign(db,1,campaign_values(10000),meta())
    if plan!='PREMIUM':
        with pytest.raises(ValueError,match='한도'):s.add_campaign(db,1,campaign_values(),meta())
    else:s.add_campaign(db,1,campaign_values(),meta());cap+=1
    assert s.count(db,'SELECT COUNT(*) AS n FROM campaigns WHERE owner=1')==cap
    assert s.one(db,'SELECT capacity FROM campaigns WHERE id=1')['capacity']==10000

def test_campaign_schedule_and_selection(db):
    member(db,1,'advertiser');member(db,2);member(db,3);member(db,4,'advertiser')
    future=(date.fromisoformat(s.today())+timedelta(days=3)).isoformat()
    with pytest.raises(ValueError,match='예약'):s.add_campaign(db,1,campaign_values(),meta(future))
    db.execute("UPDATE users SET plan='PRO' WHERE id=1")
    future_id=s.add_campaign(db,1,campaign_values(),meta(future))
    with pytest.raises(ValueError):s.apply(db,2,future_id,'신청')
    cid=s.add_campaign(db,1,campaign_values(1),meta())
    s.apply(db,2,cid,'신청');s.apply(db,2,cid,'중복');s.apply(db,3,cid,'신청2')
    assert s.count(db,'SELECT COUNT(*) AS n FROM v05_applications')==2
    with pytest.raises(ValueError):s.apply(db,4,cid,'광고주 신청')
    with pytest.raises(ValueError):s.decide(db,4,cid,2,'selected')
    s.decide(db,1,cid,2,'selected')
    with pytest.raises(ValueError,match='인원'):s.decide(db,1,cid,3,'selected')
    s.decide(db,1,cid,2,'rejected');s.decide(db,1,cid,3,'selected')
    db.execute("UPDATE v05_campaigns SET status='closed' WHERE cid=?",(cid,))
    with pytest.raises(ValueError):s.apply(db,2,cid,'마감')

def test_unlimited_favorites_and_isolation(db):
    member(db,1,'advertiser');member(db,2,'advertiser');member(db,3,public=0)
    with pytest.raises(ValueError):s.save_favorite(db,1,3)
    for i in range(4,115):member(db,i);s.save_favorite(db,1,i)
    s.save_favorite(db,1,4);s.save_favorite(db,2,4)
    assert s.count(db,'SELECT COUNT(*) AS n FROM v05_favorite_reviewers WHERE uid=1')==111
    s.save_favorite(db,1,4,True)
    assert s.count(db,'SELECT COUNT(*) AS n FROM v05_favorite_reviewers WHERE uid=2')==1

@pytest.mark.parametrize('role,slots,days',[('reviewer',5,5),('advertiser',3,7)])
def test_ad_slots_pending_active_end_and_price(db,role,slots,days):
    start=s.today();end=(date.fromisoformat(start)+timedelta(days=days)).isoformat()
    ids=[]
    for i in range(1,slots+2):member(db,i,role,'PREMIUM')
    for i in range(1,slots+1):ids.append(s.request_ad(db,i,'뷰티',days,start))
    assert not s.visible_ads(db,role,'뷰티')
    assert s.available(db,role,'뷰티',start,end)==0
    with pytest.raises(ValueError,match='정원'):s.request_ad(db,slots+1,'뷰티',days,start)
    for aid in ids:s.change_ad(db,aid,'active')
    assert len(s.visible_ads(db,role,'뷰티'))==slots
    assert not s.visible_ads(db,role,'뷰티',end)
    a=s.one(db,'SELECT * FROM v05_ads WHERE id=?',(ids[0],));assert a['price']==p.ad_price(role,days,'PREMIUM') and a['paid_at']
    s.change_ad(db,ids[0],'stopped');assert s.available(db,role,'뷰티',start,end)==1
    s.request_ad(db,slots+1,'뷰티',days,start)
    # Separate category and adjacent periods are independent.
    s.request_ad(db,slots+1,'맛집',days,start)
    s.request_ad(db,1,'뷰티',days,end)

def test_ad_duplicate_and_private_and_tamper(db):
    member(db,1,plan='PRO');member(db,2,public=0)
    with pytest.raises(ValueError):s.request_ad(db,2,'뷰티',5,s.today())
    for cat,days in [('임의',5),('뷰티',999)]:
        with pytest.raises(ValueError):s.request_ad(db,1,cat,days,s.today())
    aid=s.request_ad(db,1,'뷰티',5,s.today())
    with pytest.raises(ValueError,match='중복'):s.request_ad(db,1,'뷰티',5,s.today())
    s.change_ad(db,aid,'rejected')
    with pytest.raises(ValueError):s.change_ad(db,aid,'active')
    assert s.one(db,'SELECT paid_at FROM v05_ads WHERE id=?',(aid,))['paid_at']==''

def test_media_kit_pdf():
    from v05_mediakit import make_pdf
    data=make_pdf({'name':'리뷰어','region':'서울','category':'뷰티'},None,[{'channel':'블로그','followers':10,'url':'https://example.test'}],[{'title':'작업물','kind':'게시물','url':'https://example.test/post'}],1).read()
    assert data.startswith(b'%PDF-') and b'%%EOF' in data[-100:]

def test_jinja_templates_compile():
    from jinja2 import Environment
    tree=ast.parse((ROOT/'v05_routes.py').read_text());constants={}
    def eval_text(node):
        if isinstance(node,ast.Constant) and isinstance(node.value,str):return node.value
        if isinstance(node,ast.Name):return constants.get(node.id)
        if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add):
            a,b=eval_text(node.left),eval_text(node.right)
            return a+b if a is not None and b is not None else None
        return None
    for node in ast.walk(tree):
        if isinstance(node,ast.Assign):
            for target in node.targets:
                if isinstance(target,ast.Name) and target.id in ('F','CAT','campaign_form'):
                    value=eval_text(node.value)
                    if value is not None:constants[target.id]=value
    count=0
    for node in ast.walk(tree):
        if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id in ('render','page') and node.args:
            value=eval_text(node.args[0]);
            if value is not None:Environment(autoescape=True).from_string(value);count+=1
    assert count>=15


def test_ad_simultaneous_booking_sqlite(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    path=tmp_path/'simultaneous.db'
    with sqlite3.connect(path) as c:
        c.row_factory=sqlite3.Row
        c.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, role TEXT, plan TEXT, public INTEGER)")
        c.executemany("INSERT INTO users VALUES(?, 'advertiser','FREE',1)",[(1,),(2,)])
        s.migrate(c)
        for uid in (3,4):
            c.execute("INSERT INTO users VALUES(?,'advertiser','FREE',1)",(uid,))
            s.request_ad(c,uid,'뷰티',7,s.today())
    gate=Barrier(2)
    def book(uid):
        c=sqlite3.connect(path,timeout=10);c.row_factory=sqlite3.Row
        gate.wait(timeout=5)
        try:
            with c:s.request_ad(c,uid,'뷰티',7,s.today())
            return 'success'
        except ValueError as exc:return str(exc)
        finally:c.close()
    with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(book,[1,2]))
    assert sorted(results)==['success','광고 정원 마감']
    with sqlite3.connect(path) as c:assert c.execute('SELECT COUNT(*) FROM v05_ads').fetchone()[0]==3
