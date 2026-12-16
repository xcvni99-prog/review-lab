"""Render actual Jinja payment views in Chromium; never submit payments.
Run: python scripts/v101_checkout_layout.py /usr/bin/chromium
Requires playwright (optional, not a production dependency).
"""
import ast
import sys
from pathlib import Path
from types import SimpleNamespace
from markupsafe import Markup
from jinja2 import Environment
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(root),str(root/'tests')]
from test_v101_templates import actual_template,plans,state
import v05_policy as p
import v05_store as s
from payment_catalog import SUB,PRODUCTS,link
from payment_checkout import BUYER_ORDERS,auth_url

tree=ast.parse((root/'app.py').read_text())
source=next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(x,ast.Name) and x.id=='PAGE' for x in n.targets))
shell=Environment(autoescape=True).from_string(source)
views=[]
views.append(('/plans',None,plans(None),'main a[href*="register?next="]'))
public=actual_template('v05_routes.py','v05_ads','로그인 전에도 기간별 가격')
views.append(('/ads',None,public.render(plans=p.PLANS,slots=p.AD_SLOTS,pricing={r:{d:[p.ad_price(r,d,plan) for plan in p.PLANS] for d in p.AD_PRICES[r]} for r in p.AD_PRICES},signup={r:auth_url('/register','/ads',r) for r in p.PRICES}),'main a[href*="login?next=/ads"]'))
for role in p.PRICES:
    user=dict(name='검증 회원',role=role,plan='PRO',public=1)
    views.append(('/plans',user,plans(user,st=state()),'main form[action="/billing/checkout"] button'))
    ads=actual_template('v05_routes.py','v05_ads','내 광고 내역')
    d=next(iter(p.AD_PRICES[role]));price=p.ad_price(role,d,'PRO')
    row=dict(id=1,category='뷰티',days=d,price=price,starts=s.today(),ends='2099-01-01',status='pending',paid_at='',impressions=0,clicks=0,role=role,plan='PRO')
    body=ads.render(u=user,offers=[dict(days=days,normal=p.AD_DAILY[role]*days,price=p.ad_price(role,days,'PRO'),available=p.AD_SLOTS[role]) for days in p.AD_PRICES[role]],rows=[row],paid={},cat='뷰티',cats=p.CATEGORIES,starts=s.today(),today=s.today(),enabled=True,slots=p.AD_SLOTS[role],discount=p.DISCOUNTS['PRO'],labels={'pending':'미결제'},token='csrf-test')
    views.append(('/ads',user,body,'main form[action="/billing/ad-checkout"] button'))
    billing=actual_template('v07_routes.py','v07_billing','확인된 구독 결제·환불')
    code=SUB[role,'PRO'];order=dict(id='rl_sub_'+'c'*32,plan='PRO',amount=PRODUCTS[code][3],status='pending',created=s.stamp(),recurring_status=None)
    body=billing.render(u=user,rows=[order],state=state([order]),prices=p.PRICES[role],links={order['id']:link(code,order['id'])},enabled=True,payments=[],adpayments=[],buyer_orders=BUYER_ORDERS,order_labels={'pending':'미결제'},recurring_labels={},token='csrf-test')
    views.append(('/billing',user,body,'main form[action="/billing/checkout"] button'))
with sync_playwright() as pw:
    kw={'executable_path':sys.argv[1]} if len(sys.argv)>1 else {}
    browser=pw.chromium.launch(headless=True,args=['--no-sandbox'],**kw)
    for path,u,body,selector in views:
        html=shell.render(u=u,is_admin=False,request=SimpleNamespace(path=path),body=Markup(body))
        for width in (320,390,768,1440):
            page=browser.new_page(viewport={'width':width,'height':900})
            page.set_content(html)
            assert page.locator(selector).first.is_visible(),(path,u,width,selector)
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth'),(path,u,width,page.evaluate('document.documentElement.scrollWidth'))
            page.close()
            print(f'PASS {path} {u["role"] if u else "guest"} width={width}')
    browser.close()
