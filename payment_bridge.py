"""Authenticated Groble receiver, with durable exception ledger. No external charges initiated."""
import hashlib,hmac,time,secrets
from datetime import date,datetime
import v05_store as s
import v07_store as v
from payment_catalog import PRODUCTS,ADS,link
import v05_policy as policy

def migrate(c):
    for q in (
        'CREATE TABLE IF NOT EXISTS rl_ad_refs(ref TEXT PRIMARY KEY, aid BIGINT UNIQUE NOT NULL)',
        'CREATE TABLE IF NOT EXISTS rl_payment_events(id TEXT PRIMARY KEY, delivery TEXT UNIQUE NOT NULL, kind TEXT NOT NULL, product TEXT NOT NULL, merchant TEXT NOT NULL, ref TEXT NOT NULL, occurred DOUBLE PRECISION NOT NULL, outcome TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS rl_payments(merchant TEXT PRIMARY KEY, ref TEXT NOT NULL, product TEXT NOT NULL, amount BIGINT NOT NULL, refunded BIGINT NOT NULL DEFAULT 0)',
        'CREATE TABLE IF NOT EXISTS rl_recurring(ref TEXT PRIMARY KEY, activated TEXT NOT NULL, changed DOUBLE PRECISION NOT NULL, status TEXT NOT NULL, expires TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS rl_payment_review(id TEXT PRIMARY KEY, reason TEXT NOT NULL, created TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS rl_payment_snapshots(id TEXT PRIMARY KEY, currency TEXT NOT NULL, amount BIGINT, refund_amount BIGINT)',
        'CREATE TABLE IF NOT EXISTS rl_payment_review_notes(id TEXT PRIMARY KEY, actor BIGINT NOT NULL, note TEXT NOT NULL, resolved TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS rl_refunds(merchant TEXT NOT NULL, refunded_at DOUBLE PRECISION NOT NULL, amount BIGINT NOT NULL, PRIMARY KEY(merchant,refunded_at))',
        'CREATE TABLE IF NOT EXISTS rl_manual_plans(uid BIGINT PRIMARY KEY, plan TEXT NOT NULL)',
        'CREATE TABLE IF NOT EXISTS rl_payment_lock(id INTEGER PRIMARY KEY)'):
        c.execute(q)
    c.execute('INSERT INTO rl_payment_lock VALUES(1) ON CONFLICT(id) DO NOTHING')
def verify(headers,raw,secret):
    ts=headers.get('X-Groble-Timestamp','')
    try:
        if abs(time.time()-int(ts))>300:return False
    except (ValueError,TypeError):return False
    sig=hmac.new(secret.encode(),ts.encode()+b'.'+raw,hashlib.sha256).hexdigest()
    return bool(secret and any(hmac.compare_digest(sig,headers.get(k,'')) for k in ('X-Groble-Signature','X-Groble-Signature-Previous')))
def ad_link(c,uid,aid):
    u=s.lock_member(c,uid)
    a=s.one(c,'SELECT * FROM v05_ads WHERE id=? AND uid=?',(aid,uid))
    if not a:raise ValueError('결제 가능한 광고 신청이 아닙니다')
    s.ad_lock(c,a['role'],a['category'])
    a=s.one(c,'SELECT * FROM v05_ads WHERE id=? AND uid=?',(aid,uid))
    if not a or a['status']!='pending' or a['starts']<s.today() or a['paid_at']:raise ValueError('결제 가능한 광고 신청이 아닙니다')
    if not u['public'] or u['role']!=a['role'] or u['plan']!=a['plan']:raise ValueError('프로필 또는 등급 변경: 다시 신청하세요')
    if not s.available(c,a['role'],a['category'],a['starts'],a['ends'],a['id']):raise ValueError('광고 정원이 마감되었습니다')
    code=ADS.get((a['role'],a['plan'],a['days']))
    if not code:raise ValueError('광고 상품 정보 오류')
    if PRODUCTS[code][3]!=a['price']:raise ValueError('광고 가격 불일치')
    r=s.one(c,'SELECT ref FROM rl_ad_refs WHERE aid=?',(aid,))
    ref=r['ref'] if r else 'rl_ad_'+secrets.token_urlsafe(32)
    if not r:c.execute('INSERT INTO rl_ad_refs VALUES(?,?)',(ref,aid))
    return link(code,ref)
def epoch(value):
    d=datetime.fromisoformat(value.replace('Z','+00:00'))
    if d.tzinfo is None:raise ValueError('timezone missing')
    return d.timestamp()
def sync_access(c,order,ref,plan,expiry):
    c.execute('INSERT INTO v07_subscriptions VALUES(?,?,?,?) ON CONFLICT(uid) DO UPDATE SET plan=excluded.plan,expires=excluded.expires,source=excluded.source',(order['uid'],plan,expiry,ref))
    grant=s.one(c,'SELECT plan FROM rl_manual_plans WHERE uid=?',(order['uid'],))
    effective=max((plan,grant['plan'] if grant else 'FREE'),key=policy.tier)
    c.execute('UPDATE users SET plan=? WHERE id=?',(effective,order['uid']))

def process(c,e,delivery):
    # Serialize payment state transitions across processes; commit before acknowledging.
    c.execute('UPDATE rl_payment_lock SET id=id WHERE id=1')
    o=e['data']['object'];kind=e['type'];code=o['content']['id'];eid=e['id'];merchant=o['merchantUid'];when=epoch(e['occurredAt'])
    if s.one(c,'SELECT id FROM rl_payment_events WHERE id=? OR delivery=?',(eid,delivery)):return 'duplicate'
    prior=s.one(c,'SELECT * FROM rl_payments WHERE merchant=?',(merchant,))
    ref=o.get('sellerReference','') or (prior['ref'] if prior else '')
    def record(outcome,reason=''):
        c.execute('INSERT INTO rl_payment_events VALUES(?,?,?,?,?,?,?,?)',(eid,delivery,kind,code,merchant,ref,when,outcome))
        if reason or outcome=='review':c.execute('INSERT INTO rl_payment_review VALUES(?,?,?)',(eid,reason or '결제 식별값 확인 필요',s.stamp()))
        pricing=o.get('pricing') or {}; refund=o.get('refund') or {}
        amount=pricing.get('finalAmount'); refunded=refund.get('amount')
        c.execute('INSERT INTO rl_payment_snapshots VALUES(?,?,?,?)',(eid,str(pricing.get('currency') or refund.get('currency') or ''),amount if type(amount)==int else None,refunded if type(refunded)==int else None))
        return outcome
    if str(eid).startswith('evt_test_') or str(merchant).startswith('test_merchant_'):
        return 'ignored'
    if code not in PRODUCTS:
        return record('review','미등록 상품 식별자') if ref.startswith(('rl_sub_','rl_ad_')) else 'ignored'
    role,plan,days,price=PRODUCTS[code]
    if o['content'].get('paymentType')!=('ONE_TIME' if days else 'SUBSCRIPTION'):return record('review','결제 유형 불일치')
    if kind in ('payment.refunded','subscription_payment.refunded','payment.cancel_requested'):
        if not prior:
            matched=s.one(c,'SELECT id FROM rl_payment_events WHERE merchant=? AND product=? AND outcome=?',(merchant,code,'review'))
            if matched:return record('review','자동 연결되지 않은 원 결제 취소·환불')
            raise LookupError('original payment missing')
        if prior['product']!=code or (ref and ref!=prior['ref']):return record('review','원 결제 상품 또는 참조값 불일치')
        ref=prior['ref']
        if kind=='payment.cancel_requested':return record('review','광고 결제 취소 요청')
        refund=o['refund'];amount=refund['amount']
        if refund['currency']!='KRW' or type(amount)!=int or not 0<amount<=prior['amount']:return record('review','환불 금액 불일치')
        refunded_at=epoch(refund['refundedAt'])
        old_refund=s.one(c,'SELECT amount FROM rl_refunds WHERE merchant=? AND refunded_at=?',(merchant,refunded_at))
        if old_refund:return record('duplicate') if old_refund['amount']==amount else record('review','환불 식별 불일치')
        if prior['refunded']+amount>prior['amount']:return record('review','환불 누계 확인 필요')
        c.execute('INSERT INTO rl_refunds VALUES(?,?,?)',(merchant,refunded_at,amount))
        c.execute('UPDATE rl_payments SET refunded=refunded+? WHERE merchant=?',(amount,merchant))
        # A recurring round refund is not a subscription termination. Operator reviews access separately.
        if days and prior['refunded']+amount==prior['amount']:
            a=s.one(c,'SELECT a.* FROM v05_ads a JOIN rl_ad_refs r ON r.aid=a.id WHERE r.ref=?',(ref,))
            if a:
                s.ad_lock(c,a['role'],a['category']);c.execute("UPDATE v05_ads SET status='stopped' WHERE id=?",(a['id'],))
        return record('review','환불 확인 및 정산 검토')
    if days:
        if kind!='payment.completed':return record('review','광고 이벤트 확인 필요')
        if prior:return record('duplicate' if prior['product']==code and prior['ref']==ref else 'review')
        a=s.one(c,'SELECT a.* FROM v05_ads a JOIN rl_ad_refs r ON r.aid=a.id WHERE r.ref=?',(ref,))
        if not a or (a['role'],a['plan'],a['days'],a['price'])!=(role,plan,days,price):return record('review','광고 주문 매칭 실패')
        if o['pricing'].get('currency')!='KRW' or type(o['pricing'].get('finalAmount'))!=int or o['pricing']['finalAmount']!=price:return record('review','광고 결제 금액 불일치')
        u=s.lock_user(c,a['uid']);s.ad_lock(c,role,a['category']);a=s.one(c,'SELECT * FROM v05_ads WHERE id=?',(a['id'],))
        if not u['public'] or a['paid_at'] or a['status']!='pending' or a['starts']<s.today() or not s.available(c,role,a['category'],a['starts'],a['ends'],a['id']):return record('review','광고 집행 조건 재확인 필요')
        c.execute('INSERT INTO rl_payments(merchant,ref,product,amount) VALUES(?,?,?,?)',(merchant,ref,code,price))
        s.change_ad(c,a['id'],'active');return record('processed')
    if kind not in ('subscription_payment.completed','subscription_payment.failed','subscription.cancel_requested','subscription.terminated'):return record('review','구독 이벤트 확인 필요')
    order=s.one(c,'SELECT o.*,u.role FROM v07_orders o JOIN users u ON u.id=o.uid WHERE o.id=?',(ref,))
    if not order or (order['role'],order['plan'],order['amount'])!=(role,plan,price):return record('review','구독 주문 매칭 실패')
    u=s.lock_user(c,order['uid']);order=s.one(c,'SELECT * FROM v07_orders WHERE id=?',(ref,))
    recurring=s.one(c,'SELECT * FROM rl_recurring WHERE ref=?',(ref,));sub=o['subscription'];activated=sub.get('activatedAt')
    if not activated or (recurring and epoch(recurring['activated'])!=epoch(activated)):return record('review','구독 식별 불일치')
    if kind!='subscription_payment.completed':
        if not recurring:raise LookupError('original subscription missing')
        if when>=recurring['changed'] and recurring['status']!='terminated':
            status={'subscription_payment.failed':'past_due','subscription.cancel_requested':'cancel_requested','subscription.terminated':'terminated'}[kind]
            c.execute('UPDATE rl_recurring SET changed=?,status=? WHERE ref=?',(when,status,ref))
            if status=='terminated':
                terminated=epoch(o['termination']['terminatedAt'])
                if terminated>time.time()+300:raise ValueError('future termination')
                c.execute('DELETE FROM rl_subscription_grace WHERE ref=?',(ref,))
                current=s.one(c,'SELECT * FROM v07_subscriptions WHERE uid=?',(order['uid'],))
                if current and current['source']==ref:
                    c.execute('UPDATE v07_subscriptions SET expires=? WHERE uid=?',(s.today(),order['uid']))
                    v.expire(c,order['uid'])
            elif status=='past_due':
                failure=o.get('failure') or {}
                until=failure.get('gracePeriodEndsAt') if failure.get('isFinal') else failure.get('nextRetryAt')
                if until:
                    deadline=epoch(until)
                    if deadline>when:
                        c.execute('INSERT INTO rl_subscription_grace VALUES(?,?) ON CONFLICT(ref) DO UPDATE SET until_ts=excluded.until_ts',(ref,deadline))
                        current=s.one(c,'SELECT * FROM v07_subscriptions WHERE uid=?',(order['uid'],))
                        if deadline>time.time() and (not current or current['source']==ref):
                            sync_access(c,order,ref,plan,recurring['expires'])
        return record('processed')
    if prior:return record('duplicate' if prior['ref']==ref and prior['product']==code else 'review')
    pricing=o['pricing']
    if pricing.get('currency')!='KRW' or type(pricing.get('finalAmount'))!=int or pricing['finalAmount']!=price or sub.get('status')!='ACTIVE' or sub.get('billingCycleMonths')!=1:return record('review','구독 결제 조건 불일치')
    expiry=date.fromisoformat(sub['nextBillingDate']).isoformat()
    if epoch(activated)>when or expiry<=datetime.fromtimestamp(when,policy.KST).date().isoformat():return record('review','구독 기간 불일치')
    current=s.one(c,'SELECT * FROM v07_subscriptions WHERE uid=?',(order['uid'],))
    if s.one(c,'SELECT id FROM v07_orders WHERE receipt=? AND id<>?',(merchant,ref)):return record('review','이미 사용된 결제번호')
    if (not recurring and order['status']!='pending') or (current and current['source']!=ref and current['expires']>s.today()) or (recurring and recurring['status']=='terminated'):return record('review','기존 구독 또는 취소 주문 확인 필요')
    c.execute('INSERT INTO rl_payments(merchant,ref,product,amount) VALUES(?,?,?,?)',(merchant,ref,code,price))
    if recurring and when<recurring['changed']:return record('processed')
    if recurring:expiry=max(expiry,recurring['expires'])
    c.execute('DELETE FROM rl_subscription_grace WHERE ref=?',(ref,))
    c.execute("INSERT INTO rl_recurring VALUES(?, ?, ?, 'active', ?) ON CONFLICT(ref) DO UPDATE SET changed=excluded.changed,status=excluded.status,expires=excluded.expires",(ref,activated,when,expiry))
    c.execute("UPDATE v07_orders SET status='paid',receipt=COALESCE(receipt,?),confirmed=? WHERE id=?",(merchant,s.stamp(),ref))
    if expiry>s.today():
        if not recurring and not current and u['plan']!='FREE':
            c.execute('INSERT INTO rl_manual_plans VALUES(?,?) ON CONFLICT(uid) DO NOTHING',(order['uid'],u['plan']))
        sync_access(c,order,ref,plan,expiry)
    return record('processed')
