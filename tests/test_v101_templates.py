"""Render the actual checkout template strings with strict Jinja (no Flask needed)."""
import ast
from pathlib import Path
import pytest
from jinja2 import Environment, StrictUndefined
import v05_policy as p
import v05_store as s
from payment_catalog import PRODUCTS, SUB, link
from payment_checkout import BUYER_ORDERS,auth_url

ROOT=Path(__file__).resolve().parents[1]
ENV=Environment(autoescape=True,undefined=StrictUndefined)


def actual_template(file,fn,marker):
    tree=ast.parse((ROOT/file).read_text())
    def string(node):
        if isinstance(node,ast.Constant) and isinstance(node.value,str):return node.value
        if isinstance(node,ast.Name) and node.id=='F':return '<input type="hidden" name="csrf" value="{{ token }}">'
        if isinstance(node,ast.BinOp) and isinstance(node.op,ast.Add):return string(node.left)+string(node.right)
        raise ValueError
    func=next(n for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name==fn)
    for n in ast.walk(func):
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('page','render') and n.args:
            try:body=string(n.args[0])
            except ValueError:continue
            if marker in body:return ENV.from_string(body)
    raise AssertionError((file,fn,marker))


def state(pending=(),sub=None,recurring=None):return dict(pending=list(pending),sub=sub,recurring=recurring,blocked=bool(sub or recurring))


def plans(member,enabled=True,st=None):
    t=actual_template('v05_routes.py','plans','월 자동결제 구독료')
    return t.render(member=member,state=st,enabled=enabled,plans=p.PLANS,prices=p.PRICES,discounts=p.DISCOUNTS,benefits={'reviewer':p.REVIEWER_BENEFITS,'advertiser':p.ADVERTISER_BENEFITS},signup={r:auth_url('/register','/plans',r) for r in p.PRICES},signin={r:auth_url('/login','/plans',r) for r in p.PRICES},token='csrf-test')


def test_guest_plans_and_ads_templates():
    body=plans(None)
    assert 'action="/billing/checkout"' not in body and '/register?next=' in body
    t=actual_template('v05_routes.py','v05_ads','로그인 전에도 기간별 가격')
    body=t.render(plans=p.PLANS,slots=p.AD_SLOTS,pricing={r:{d:[p.ad_price(r,d,plan) for plan in p.PLANS] for d in p.AD_PRICES[r]} for r in p.AD_PRICES},signup={r:auth_url('/register','/ads',r) for r in p.PRICES})
    for _,(_,_,days,price) in PRODUCTS.items():
        if days:assert f'{price:,}원' in body
    assert '로그인하고 광고 신청' in body


@pytest.mark.parametrize('role',p.PRICES)
@pytest.mark.parametrize('plan',p.PLANS)
def test_member_plan_templates(role,plan):
    member=dict(role=role,plan=plan)
    body=plans(member,st=state())
    assert body.count('action="/billing/checkout"')==2
    assert body.count('value="'+role+'"')==2 and 'csrf-test' in body
    body=plans(member,st=state([dict(plan='PRO')]))
    assert body.count('action="/billing/checkout"')==1 and '결제 이어서 진행' in body
    body=plans(member,st=state(sub={'expires':'2099-01-01'}))
    assert 'action="/billing/checkout"' not in body
    assert '기존 구독·신청 관리' in body
    body=plans(member,enabled=False,st=state())
    assert 'action="/billing/checkout"' not in body and '결제 준비 중' in body


@pytest.mark.parametrize('role',p.PRICES)
@pytest.mark.parametrize('plan',p.PLANS)
def test_ad_template(role,plan):
    t=actual_template('v05_routes.py','v05_ads','내 광고 내역')
    days=next(iter(p.AD_PRICES[role]));price=p.ad_price(role,days,plan)
    a=dict(id=1,category='뷰티',days=days,price=price,starts=s.today(),ends='2099-01-01',status='pending',impressions=0,clicks=0,paid_at='',role=role,plan=plan)
    params=dict(u=dict(role=role,plan=plan,public=1,name="회원"),offers=[dict(days=d,normal=p.AD_DAILY[role]*d,price=p.ad_price(role,d,plan),available=p.AD_SLOTS[role]) for d in p.AD_PRICES[role]],rows=[a],paid={},cat='뷰티',cats=p.CATEGORIES,starts=s.today(),today=s.today(),enabled=True,slots=p.AD_SLOTS[role],discount=p.DISCOUNTS[plan],labels={'pending':'미결제'},token='csrf-test')
    body=t.render(**params)
    assert body.count('광고 신청 및 결제')==len(p.AD_PRICES[role]) and '광고 결제창 다시 열기' in body
    assert f'{price:,}원' in body and 'csrf-test' in body
    params['u']['public']=0
    body=t.render(**params)
    assert '공개 프로필 설정' in body and '광고 결제창 다시 열기' not in body
    params['u']['public']=1;params['enabled']=False
    assert '광고 결제창 다시 열기' not in t.render(**params)
    params['enabled']=True;a['status']='active';a['paid_at']='paid';params['paid']={1:dict(amount=price,refunded=0,merchant='receipt-only')}
    body=t.render(**params)
    assert 'receipt-only' in body and '미결제 신청 취소' not in body


@pytest.mark.parametrize('role',p.PRICES)
def test_billing_template(role):
    t=actual_template('v07_routes.py','v07_billing','확인된 구독 결제·환불')
    code=SUB[role,'PRO'];r=dict(id='rl_sub_test',plan='PRO',amount=PRODUCTS[code][3],status='pending',created='2026-01-01',recurring_status=None)
    params=dict(u=dict(role=role,plan='FREE'),rows=[r],state=state([r]),prices=p.PRICES[role],links={r['id']:link(code,r['id'])},enabled=True,payments=[],adpayments=[],buyer_orders=BUYER_ORDERS,order_labels={'pending':'미결제','paid':'결제 확인'},recurring_labels={'active':'구독 이용 중'},token='csrf-test')
    body=t.render(**params)
    assert BUYER_ORDERS in body and link(code,r['id']) in body and '결제창 열기' in body
    params['state']=state(sub={'expires':'2099-01-01'},recurring={'status':'active','expires':'2099-01-01'});params['links']={};r['status']='paid';r['recurring_status']='active'
    params['payments']=[dict(plan='PRO',amount=r['amount'],refunded=500,merchant='test-merchant')]
    params['adpayments']=[dict(category='뷰티',days=7,starts='2026-01-01',ends='2026-01-08',amount=33000,refunded=0,merchant='ad-merchant')]
    body=t.render(**params)
    assert '구독 이용 중' in body and 'test-merchant' in body and 'ad-merchant' in body
    assert 'action="/billing/checkout"' not in body
