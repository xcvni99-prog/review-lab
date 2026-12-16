"""Render actual shared shell and advertiser template, not a standalone mock."""
import ast
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment
from markupsafe import Markup
from test_v101_templates import actual_template
import pytest
ROOT=Path(__file__).resolve().parents[1]

def render(role='advertiser',admin=True,welcome=False):
    t=actual_template('v05_routes.py','advertiser','공개 광고주')
    user=dict(name='운영자',role=role,plan='PREMIUM',id=1) if role else None
    body=t.render(u=user,cats=['뷰티','맛집'],cat='뷰티',rows=[],ads=[])
    tree=ast.parse((ROOT/'app.py').read_text())
    shell=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(k,ast.Name) and k.id=='PAGE' for k in n.targets))
    return Environment(autoescape=True).from_string(shell).render(u=user,is_admin=admin,body=Markup(body),request=SimpleNamespace(path='/advertiser',args={}),welcome=False,welcome130=1 if welcome else None,unread130=0)

def test_advertiser_a_layout():
    text=render()
    assert 'class="v141-action-group"' in text and 'class="v141-filter-group"' in text
    assert text.index('class="v141-action-group"')<text.index('class="v141-filter-group"')
    assert '<a class="btn light" href="/dashboard">내 공고 관리</a>' in text
    assert '<a class="btn" href="/campaign/new">공고 등록</a>' in text
    assert '<form class="v141-filter" method="get">' in text
    assert '<option selected>뷰티</option>' in text

@pytest.mark.parametrize('role',[None,'reviewer'])
def test_advertiser_role_kept(role):
    text=render(role,False)
    body=text.split('<main id="main-content">',1)[1].split('</main>',1)[0]
    assert 'class="v141-action-group"' not in body
    assert 'class="v141-filter-group"' in body
    assert 'href="/campaign/new"' not in body

def test_center_styles_and_links():
    text=render(welcome=True)
    assert '.v10-footer{justify-content:center;align-items:center;text-align:center' in text
    assert 'aside .admin-plan{margin:16px auto;text-align:center;display:flex;flex-direction:column;align-items:center' in text
    assert '.v130-welcome-dialog{position:fixed;inset:0;margin:auto' in text
    assert 'class="v141-welcome-links"' in text and 'id="v130-snooze"' in text
    footer=text.split('<footer class="v10-footer">',1)[1].split('</footer>',1)[0]
    for path in ('/terms','/privacy','/refund-policy','/guide','/support'):assert 'href="'+path+'"' in footer
    assert '--rl-control:44px' in text
    assert '604800000' in text
