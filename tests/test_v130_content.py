import pytest
from test_v05_policy_store import db,member
import v130_store as s
import v06_store,v07_store,v10_support
from v05_store import today

@pytest.fixture
def ready(db):
    v06_store.migrate(db);v07_store.migrate(db);v10_support.migrate(db);s.migrate(db)
    member(db,1);member(db,2,'advertiser');member(db,3)
    return db

def test_editorial_crud(ready):
    c=ready
    a=s.save(c,'notice','첫 공지','내용');b=s.save(c,'notice','고정','내용',pinned=True)
    assert [r['id'] for r in s.content(c,'notice')]==[b,a]
    s.save(c,'notice','비공개','내용',enabled=False,ident=b)
    assert len(s.content(c,'notice'))==1
    assert len(s.content(c,'notice',True))==2
    s.remove(c,a,'banner');assert len(s.content(c,'notice'))==1
    s.remove(c,a,'notice');assert not s.content(c,'notice')

@pytest.mark.parametrize('value',['javascript:alert(1)','//evil.test','/\\evil.test','https://u:p@example.test','https://example.test/\nfoo','http://example.test'])
def test_unsafe_links(value):
    with pytest.raises(ValueError):s.safe_link(value)

def test_safe_links():
    assert s.safe_link('/plans')=='/plans'
    assert s.safe_link('https://example.test/a')=='https://example.test/a'

def test_notification_isolation(ready):
    c=ready;ident=s.save(c,'notice','공지','내용')
    c.execute("INSERT INTO proposals(sender,receiver,message,status) VALUES(2,1,'private','대기')")
    one=s.notifications(c,1);three=s.notifications(c,3)
    assert any(r['kind']=='협업' for r in one)
    assert not any(r['kind']=='협업' for r in three)
    assert s.mark(c,3,next(r['key'] for r in one if r['kind']=='협업'))==0
    assert s.mark(c,1,'notice:'+ident)==1
    assert not next(r for r in s.notifications(c,3) if r['key']=='notice:'+ident)['read']
    assert s.mark(c,1,'all')==1
    assert s.mark(c,1,'all')==0

def test_ad_enrichment(ready):
    c=ready;c.execute("INSERT INTO v05_profiles(uid,bio,business) VALUES(1,'소개','업체')")
    c.execute("INSERT INTO v05_portfolio(uid,title,channel,kind,category,url,image) VALUES(1,'제목','블로그','게시물','뷰티','https://example.test','https://example.test/image.jpg')")
    rows=s.enrich_ads(c,[dict(uid=1,id=123,category='뷰티',name='닉네임')])
    assert rows[0]['bio']=='소개' and rows[0]['image'].endswith('.jpg')
    assert c.execute('SELECT COUNT(*) FROM v05_ads').fetchone()[0]==0

def test_due_notification(ready):
    c=ready;c.execute("INSERT INTO v06_jobs(advertiser,reviewer,title,due,status,created) VALUES(2,1,'업무',?,'working',?)",(today(),today()))
    assert any(r['kind']=='일정' for r in s.notifications(c,1))
    assert not any(r['kind']=='일정' for r in s.notifications(c,3))

def test_creative_scoped(ready):
    c=ready;s.save_creative(c,2,'https://example.test/brand.jpg','브랜드 소개')
    rows=s.enrich_ads(c,[dict(uid=1,name='reviewer'),dict(uid=2,name='brand')])
    assert rows[0]['image']=='' and rows[1]['bio']=='브랜드 소개'
    assert rows[1]['image']=='https://example.test/brand.jpg'
    with pytest.raises(ValueError):s.save_creative(c,2,'/local','bad')

def test_ad_card_template_escapes():
    import ast
    from pathlib import Path
    from jinja2 import Environment
    tree=ast.parse((Path(__file__).resolve().parents[1]/'v130_routes.py').read_text())
    tpl=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=='AD_CARD')
    text=Environment(autoescape=True).from_string(tpl).render(ads=[dict(id=42,image='',business='',name='<script>bad()</script>',category='뷰티',bio='홍보')])
    assert 'AD · 유료 홍보' in text and '/ads/42/visit' in text and 'v130-ad-art' in text
    assert '<script>bad()</script>' not in text
