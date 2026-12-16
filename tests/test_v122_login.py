import ast
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment
from markupsafe import Markup
from v122_login import LOGIN


def rendered(**kw):
    root=Path(__file__).resolve().parents[1]
    tree=ast.parse((root/'app.py').read_text())
    page=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PAGE' for t in n.targets))
    env=Environment(autoescape=True)
    data=dict(token='sample-token',email='',destination='/',signup='/register',error='',retry=False)
    data.update(kw)
    body=env.from_string(LOGIN).render(**data)
    return env.from_string(page).render(u=None,is_admin=False,request=SimpleNamespace(path='/login',args={}),body=Markup(body),welcome=False)


def test_controls():
    html=rendered()
    assert 'name="csrf" value="sample-token"' in html
    assert 'type="password" autocomplete="current-password"' in html
    assert 'type="button" aria-controls="v122-password"' in html
    assert '이메일 기억하기' in html
    assert 'localStorage.setItem(key,email.value.trim())' in html
    assert 'localStorage.removeItem(key)' in html
    assert '메인 홈으로 돌아가기' in html


def test_errors_escaped():
    html=rendered(email='"<script>alert(1)</script>',error='<script>bad()</script>')
    assert '<script>bad()</script>' not in html
    assert '&lt;script&gt;bad()&lt;/script&gt;' in html
    assert 'role="alert"' in html
    assert 'value="&#34;&lt;script&gt;' in html


def test_footer_links():
    html=rendered()
    footer=html.split('<footer class="v10-footer">')[1].split('</footer>')[0]
    for path in ('/terms','/privacy','/refund-policy','/guide'):
        assert 'href="'+path+'"' in footer
    assert 'main:has(.v122-login) .v10-footer{justify-content:center' in html


def test_retry():
    assert '보안 세션이 만료되었습니다' in rendered(retry=True)
