import ast
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment
from markupsafe import Markup
import pytest
from test_v101_templates import actual_template, plans, state
ROOT=Path(__file__).resolve().parents[1]

@pytest.mark.parametrize('role,plan,admin',[(None,None,False),('reviewer','FREE',False),('reviewer','PREMIUM',False),('advertiser','PRO',False),('advertiser','FREE',True)])
def test_navigation(role,plan,admin):
    tree=ast.parse((ROOT/'app.py').read_text())
    source=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PAGE' for t in n.targets))
    html=Environment(autoescape=True).from_string(source).render(u=dict(name='회원',role=role,plan=plan) if role else None,is_admin=admin,request=SimpleNamespace(path='/',args={}),body=Markup('<h1>홈</h1>'))
    assert 'aria-label="모바일 빠른 메뉴"' in html
    assert ('href="/admin/support"' in html)==admin
    assert ('href="/mediakit"' in html)==(role=='reviewer' and plan!='FREE')

@pytest.mark.parametrize('role',['reviewer','advertiser'])
def test_plan_cards_keep_checkout(role):
    html=plans(dict(role=role,plan='FREE'),st=state())
    assert html.count('class="v11-plan"')==6
    assert html.count('action="/billing/checkout"')==2

def test_home_external_cards():
    t=actual_template('app.py','home','external_sections')
    args=dict(u=None,rows=[],proposals=[],q='',choices=dict(category=[],region=[],channel=[]),mode='all',promoted=[],request=SimpleNamespace(args={}),external_stats=dict(n=1,sources=1),closing_stats=dict(n=0),paid_stats=dict(n=1),external_sections=[dict(title='신규 체험단',link='/external',cards=[dict(title='실제 공고 예시',source='테스트',kind='방문형',image=None,region='서울',channel='블로그',benefit='식사권',fee=10000,deadline='2026-12-31',url='https://example.test/campaign')])])
    html=t.render(**args)
    assert '실제 공고 예시' in html and '10,000원' in html and '1건' in html
    args['external_sections']=[]
    assert '실제 공고 예시' not in t.render(**args)

@pytest.mark.parametrize('role',['reviewer','advertiser'])
def test_dashboard_empty(role):
    t=actual_template('v05_routes.py','v05_dashboard','v11-stats')
    html=t.render(u=dict(role=role,plan='FREE',name='회원'),rows=[],labels={})
    assert '0건' in html and '아직 활동 내역이 없습니다' in html
