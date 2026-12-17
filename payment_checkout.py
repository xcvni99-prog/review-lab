"""Server-owned checkout entry points. No charge is performed by these helpers."""
import os
from datetime import date, timedelta
from urllib.parse import urlencode
import v05_policy as policy
import v05_store as s
import v07_store as orders
import payment_bridge as bridge
from payment_catalog import SUB, ADS, PRODUCTS, link

BUYER_ORDERS = 'https://www.groble.im/manage/purchase'
RETURN_PATHS = ('/plans', '/ads', '/billing', '/support', '/profile')


def enabled():
    return os.getenv('GROBLE_PAYMENTS_ENABLED') == '1' and bool(os.getenv('GROBLE_WEBHOOK_SECRET'))


def safe_return(value):
    return value if value in RETURN_PATHS else '/'


def auth_url(path, destination, role=None):
    if path not in ('/login', '/register'):
        raise ValueError('인증 경로 오류')
    target = safe_return(destination)
    params = {'next': target} if target != '/' else {}
    if role in policy.PRICES:
        params['role'] = role
    return path + ('?' + urlencode(params) if params else '')


def subscription_state(c, uid):
    pending = c.execute("SELECT * FROM v07_orders WHERE uid=? AND status='pending' ORDER BY created DESC,id DESC", (uid,)).fetchall()
    sub = s.one(c, 'SELECT * FROM v07_subscriptions WHERE uid=?', (uid,))
    recurring = s.one(c, "SELECT r.* FROM rl_recurring r JOIN v07_orders o ON o.id=r.ref WHERE o.uid=? AND r.status<>'terminated' ORDER BY r.changed DESC LIMIT 1", (uid,))
    return {'pending': pending, 'sub': sub, 'recurring': recurring, 'blocked': bool(sub or recurring)}


def subscription_link(c, uid, role, plan):
    u = s.lock_user(c, uid)
    code = SUB.get((role, plan))
    if not code or role != u['role']:
        raise ValueError('현재 회원 유형의 유료 요금제를 선택하세요.')
    state = subscription_state(c, uid)
    if state['blocked']:
        raise ValueError('기존 구독의 해지 및 이용기간 종료 후 다시 신청하세요.')
    pending = state['pending']
    if pending:
        if len(pending) != 1 or pending[0]['plan'] != plan:
            raise ValueError('다른 미결제 신청이 있습니다. 구독 및 결제 관리에서 먼저 확인하세요.')
        row = pending[0]
        if row['amount'] != PRODUCTS[code][3]:
            raise ValueError('기존 신청의 금액이 다릅니다. 결제 관리에서 확인하세요.')
        ref = row['id']
    else:
        ref = orders.order(c, uid, plan)
    return link(code, ref)


def ad_checkout(c, uid, role, plan, category, days, starts):
    u = s.lock_member(c, uid)
    if role != u['role'] or plan != u['plan'] or (role, plan, days) not in ADS:
        raise ValueError('회원 유형이나 등급이 변경되었습니다. 광고센터에서 가격을 다시 확인하세요.')
    if not u['public']:
        raise ValueError('프로필 관리에서 공개 프로필을 먼저 설정하세요.')
    if category not in policy.CATEGORIES or starts < s.today():
        raise ValueError('광고 카테고리와 시작일을 다시 선택하세요.')
    try:
        if date.fromisoformat(starts).isoformat() != starts:
            raise ValueError('날짜 형식 오류')
        (date.fromisoformat(starts) + timedelta(days=days)).isoformat()
    except (ValueError, OverflowError):
        raise ValueError('광고 시작일이 올바르지 않습니다.') from None
    # All reservations use the existing user/category lock order.
    s.ad_lock(c, role, category)
    row = s.one(c, "SELECT id FROM v05_ads WHERE uid=? AND role=? AND plan=? AND category=? AND days=? AND starts=? AND status='pending' AND paid_at='' ORDER BY id LIMIT 1", (uid, role, plan, category, days, starts))
    aid = row['id'] if row else s.request_ad(c, uid, category, days, starts)
    return bridge.ad_link(c, uid, aid)
