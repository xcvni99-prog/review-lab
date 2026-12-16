import ast
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment, StrictUndefined
from test_v142_design import shell
ROOT=Path(__file__).resolve().parents[1]

def home_body(stats=(0,0),member=False,popular=(),banners=()):
    tree=ast.parse((ROOT/'app.py').read_text())
    fn=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name=='home')
    template=next(n.value for n in ast.walk(fn) if isinstance(n,ast.Constant) and isinstance(n.value,str) and 'v143-community-promo' in n.value)
    return Environment(autoescape=True,undefined=StrictUndefined).from_string(template).render(community_stats140=stats,community_popular140=popular,banners130=banners,notices130=[],external_stats={'n':0},closing_stats={'n':0},paid_stats={'n':0},q='',choices={'category':[],'region':[],'channel':[]},request=SimpleNamespace(args={}),mode='all',promoted=[],u={'role':'reviewer'} if member else None,external_sections=[],rows=[],proposals=[])

def test_zero_stats_hidden_and_features_present():
    html=home_body()
    assert '리뷰어 회원 0명' not in html and '모집 중 0건' not in html
    assert html.count('class="v143-feature"')==4
    assert '모든 리뷰어에게 열린 공간' in html and 'href="/community"' in html
    assert 'class="v143-promo-stats"' not in html

def test_real_stats_independently_visible():
    for stats in [(2,0),(0,3),(2,3)]:
        html=home_body(stats)
        assert ('리뷰어 회원 2명' in html)==bool(stats[0])
        assert ('모집 중 3건' in html)==bool(stats[1])
        assert '회원 0명' not in html and '모집 중 0건' not in html

def test_popular_and_event_links_escaped_and_retained():
    html=home_body((2,3),True,[{'id':17,'title':'<script>test</script>'}],[{'tone':'pink','title':'이벤트','body':'안내','link':'/guide'}])
    assert 'href="/community/post/17"' in html and '&lt;script&gt;test&lt;/script&gt;' in html
    assert 'href="/guide" rel="noopener noreferrer"' in html
    assert 'class="v130-banner pink"' in html

def test_home_search_and_role_links_retained():
    html=home_body(member=True)
    for link in ['/register?role=reviewer','/register?role=advertiser','/external/recommended','/external/recent']:
        assert 'href="'+link+'"' in html
    assert 'action="/external"' in html
    assert 'v143-promo-header' in shell(html,True,'/')
