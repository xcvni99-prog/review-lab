import ast
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment, StrictUndefined
from markupsafe import Markup
from test_v141_design import render
from v140_store import BOARDS
ROOT=Path(__file__).resolve().parents[1]

def literal(file,name):
    tree=ast.parse((ROOT/file).read_text())
    return next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(k,ast.Name) and k.id==name for k in n.targets))

def community_body(member=False):
    env=Environment(autoescape=True,undefined=StrictUndefined)
    if not member:return env.from_string(literal('v140_routes.py','INTRO')).render(boards=BOARDS)
    tree=ast.parse((ROOT/'v140_routes.py').read_text())
    fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='community')
    def val(n):
        if isinstance(n,ast.Constant):return n.value
        if isinstance(n,ast.Name):return literal('v140_routes.py',n.id)
        return val(n.left)+val(n.right)
    body=next(val(n.args[0]) for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='page' and isinstance(n.args[0],ast.BinOp))
    return env.from_string(body).render(boards=BOARDS,notices=[],board='',mode='',q='',sort='new',period='',n=1,rows=[],popular=[],zipstats=[('리뷰어 회원',0),('오늘 작성된 글',0),('품앗이 모집 중',0)],today='2026-12-16',more=False,prev='',next='')

def shell(body,member=False,path='/community'):
    return Environment(autoescape=True).from_string(literal('app.py','PAGE')).render(u=dict(name='테스트',role='reviewer',plan='FREE',id=1) if member else None,is_admin=False,body=Markup(body),request=SimpleNamespace(path=path,args={}),welcome=False,welcome130=None,unread130=0)

def test_public_cards():
    body=community_body()
    assert body.count('class="v142-board v142-board-')==8
    assert body.count('<svg viewBox=')==8
    assert all(v in body for v in BOARDS.values())
    assert '/register?role=reviewer' in body and '게시글은 리뷰어 회원에게만 공개됩니다' in body
    assert 'href="/community?board=' not in body

def test_member_cards_and_empty():
    body=community_body(True)
    assert body.count('class="v142-board v142-board-')==8
    assert all('href="/community?board='+k+'"' in body for k in BOARDS)
    assert 'class="v142-empty"' in body and 'href="/community/new"' in body
    assert 'name="q"' in body and 'name="sort"' in body

def test_shared_style_and_footer():
    html=shell(community_body())
    assert 'repeat(4,minmax(0,1fr))' in html and 'repeat(2,minmax(0,1fr))' in html
    assert 'class="v10-footer"' in html and 'class="v142-hero-art"' in html
    assert 'prefers-reduced-motion' in html

def test_advertiser_a_unchanged():
    html=render(welcome=True)
    assert 'class="v141-action-group"' in html and 'class="v141-filter-group"' in html
    assert 'class="admin-plan"' in html and 'id="v130-snooze"' in html
