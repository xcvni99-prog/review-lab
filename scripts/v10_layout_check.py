"""Browser check of actual shell template rendered with fixture data (no Flask required).
Run: python scripts/v10_layout_check.py [chromium executable]
"""
import ast
import sys
from pathlib import Path
from types import SimpleNamespace
from jinja2 import Environment
from markupsafe import Markup
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
tree=ast.parse((root/'app.py').read_text())
source=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='PAGE' for x in n.targets))
template=Environment(autoescape=True).from_string(source)
body=Markup('<h1>1:1 문의</h1><section><form class="v06-form"><label>문의 내용<textarea></textarea></label><button>문의 접수</button></form></section><section><p class="v10-message">'+('longreference'*60)+'</p></section>')
with sync_playwright() as pw:
    kw={'executable_path':sys.argv[1]} if len(sys.argv)>1 else {}
    browser=pw.chromium.launch(headless=True,args=['--no-sandbox'],**kw)
    for role,plan,admin in [('reviewer','FREE',False),('reviewer','PREMIUM',False),('advertiser','PRO',False),('advertiser','FREE',True)]:
        html=template.render(u={'name':'테스트','role':role,'plan':plan},is_admin=admin,request=SimpleNamespace(path='/support'),body=body)
        for width in (320,390,768,1440):
            page=browser.new_page(viewport={'width':width,'height':900})
            page.set_content(html)
            sidebar=page.locator('#v10-sidebar')
            if width<=900:
                assert not sidebar.is_visible(),(role,plan,width)
                page.locator('.v10-menu-label').click()
                assert sidebar.is_visible()
            else:assert sidebar.is_visible()
            assert sidebar.locator('a[href="/support"]').is_visible()
            assert sidebar.locator('a[href="/admin/support"]').count()==int(admin)
            assert sidebar.locator('a[href="/mediakit"]').count()==int(role=='reviewer' and plan!='FREE')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),(role,plan,width,page.evaluate('document.documentElement.scrollWidth'))
            if width<=900:
                page.locator('.v10-menu-label').click()
                assert not sidebar.is_visible()
            page.close()
            print(f'PASS {role} {plan} admin={admin} width={width}')
    browser.close()
