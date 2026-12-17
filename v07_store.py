"""Additive billing ledger and operating reports. No money is held by the platform."""
from external_query import ACTIVE_SOURCE
import calendar,time
from datetime import date, timedelta
import secrets
import v05_store as s
import v05_policy as p
SCHEMA=(
"CREATE TABLE IF NOT EXISTS rl_manual_plans (uid BIGINT PRIMARY KEY, plan TEXT NOT NULL)",
"CREATE TABLE IF NOT EXISTS rl_subscription_grace(ref TEXT PRIMARY KEY, until_ts DOUBLE PRECISION NOT NULL)",
"CREATE TABLE IF NOT EXISTS rl_recurring(ref TEXT PRIMARY KEY, activated TEXT NOT NULL, changed DOUBLE PRECISION NOT NULL, status TEXT NOT NULL, expires TEXT NOT NULL)",
"CREATE TABLE IF NOT EXISTS v07_orders (id TEXT PRIMARY KEY, uid BIGINT NOT NULL, plan TEXT NOT NULL, amount BIGINT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL, receipt TEXT UNIQUE, confirmed TEXT NOT NULL DEFAULT '')",
"CREATE TABLE IF NOT EXISTS v07_subscriptions (uid BIGINT PRIMARY KEY, plan TEXT NOT NULL, expires TEXT NOT NULL, source TEXT NOT NULL)",
"CREATE TABLE IF NOT EXISTS v07_views (viewer BIGINT NOT NULL, target BIGINT NOT NULL, day TEXT NOT NULL, PRIMARY KEY(viewer,target,day))",
"CREATE TABLE IF NOT EXISTS v07_rewards (jid BIGINT PRIMARY KEY, confirmed TEXT NOT NULL, amount BIGINT NOT NULL)",
"CREATE TABLE IF NOT EXISTS v07_reports (id TEXT PRIMARY KEY, uid BIGINT NOT NULL, target BIGINT NOT NULL, reason TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL, resolution TEXT NOT NULL DEFAULT '')",
"CREATE INDEX IF NOT EXISTS v07_orders_uid ON v07_orders(uid)",
"CREATE INDEX IF NOT EXISTS v07_views_target ON v07_views(target,day)",
)
def migrate(c):
    for q in SCHEMA:c.execute(q)
def next_month(d):
    y,m=(d.year+1,1) if d.month==12 else (d.year,d.month+1)
    return date(y,m,min(d.day,calendar.monthrange(y,m)[1]))
def expire(c,uid=None):
    sql='SELECT * FROM v07_subscriptions WHERE expires<=?';args=[s.today()]
    if uid is not None:sql+=' AND uid=?';args.append(uid)
    for r in c.execute(sql+' ORDER BY uid',args).fetchall():
        u=s.lock_user(c,r['uid']);fresh=s.one(c,'SELECT * FROM v07_subscriptions WHERE uid=?',(r['uid'],))
        if fresh and fresh['expires']<=s.today():
            grace=s.one(c,'SELECT until_ts FROM rl_subscription_grace WHERE ref=?',(fresh['source'],))
            if grace and grace['until_ts']>time.time():continue
            grant=s.one(c,'SELECT plan FROM rl_manual_plans WHERE uid=?',(r['uid'],))
            if grant or u['plan']==fresh['plan']:c.execute('UPDATE users SET plan=? WHERE id=?',(grant['plan'] if grant else 'FREE',r['uid']))
            c.execute('DELETE FROM v07_subscriptions WHERE uid=?',(r['uid'],))
def order(c,uid,plan):
    u=s.lock_user(c,uid)
    if plan not in ('PRO','PREMIUM'):raise ValueError('유료 요금제를 선택하세요')
    if s.one(c,"SELECT id FROM v07_orders WHERE uid=? AND status='pending'",(uid,)):raise ValueError('기존 결제 신청을 먼저 확인하세요')
    if s.one(c,"SELECT r.ref FROM rl_recurring r JOIN v07_orders o ON o.id=r.ref WHERE o.uid=? AND r.status<>'terminated'",(uid,)):raise ValueError('기존 정기결제를 먼저 해지하세요')
    if s.one(c,'SELECT uid FROM v07_subscriptions WHERE uid=? AND expires>?',(uid,s.today())):raise ValueError('기존 이용 기간이 종료된 후 신청하세요')
    oid='rl_sub_'+secrets.token_hex(16);amount=p.PRICES[u['role']][p.tier(plan)]
    c.execute("INSERT INTO v07_orders(id,uid,plan,amount,status,created) VALUES(?,?,?,?,'pending',?)",(oid,uid,plan,amount,s.stamp()));return oid
def confirm(c,oid,receipt,amount):
    row=s.one(c,'SELECT * FROM v07_orders WHERE id=?',(oid,))
    if not row:raise ValueError('주문 없음')
    u=s.lock_user(c,row['uid']);row=s.one(c,'SELECT * FROM v07_orders WHERE id=?',(oid,))
    receipt=receipt.strip()
    if not receipt or len(receipt)>180 or amount!=row['amount']:raise ValueError('주문번호 또는 결제 금액 오류')
    if row['status']=='paid' and row['receipt']==receipt:return
    if row['status']!='pending' or s.one(c,'SELECT id FROM v07_orders WHERE receipt=?',(receipt,)):raise ValueError('이미 처리된 주문 또는 영수증')
    old=s.one(c,'SELECT * FROM v07_subscriptions WHERE uid=?',(row['uid'],));start=date.fromisoformat(s.today())
    if old and old['expires']>s.today():
        if old['plan']!=row['plan']:raise ValueError('기존 구독 종료 후 다른 등급을 신청하세요')
        start=date.fromisoformat(old['expires'])
    end=next_month(start).isoformat()
    c.execute("UPDATE v07_orders SET status='paid',receipt=?,confirmed=? WHERE id=?",(receipt,s.stamp(),oid))
    c.execute("INSERT INTO v07_subscriptions(uid,plan,expires,source) VALUES(?,?,?,?) ON CONFLICT(uid) DO UPDATE SET plan=excluded.plan,expires=excluded.expires,source=excluded.source",(row['uid'],row['plan'],end,oid))
    if not old and u['plan']!='FREE':
        c.execute('INSERT INTO rl_manual_plans VALUES(?,?) ON CONFLICT(uid) DO NOTHING',(row['uid'],u['plan']))
    grant=s.one(c,'SELECT plan FROM rl_manual_plans WHERE uid=?',(row['uid'],))
    effective=max((row['plan'],grant['plan'] if grant else 'FREE'),key=p.tier)
    c.execute('UPDATE users SET plan=? WHERE id=?',(effective,row['uid']))
def cancel(c,uid,oid):
    s.lock_user(c,uid);c.execute("UPDATE v07_orders SET status='cancelled' WHERE id=? AND uid=? AND status='pending'",(oid,uid))
def view(c,viewer,target):
    if viewer==target:return
    a=s.one(c,'SELECT role FROM users WHERE id=?',(viewer,));b=s.one(c,'SELECT role,public FROM users WHERE id=?',(target,))
    if a and b and a['role']!=b['role'] and b['public']:
        c.execute('INSERT INTO v07_views(viewer,target,day) VALUES(?,?,?) ON CONFLICT(viewer,target,day) DO NOTHING',(viewer,target,s.today()))
def reward(c,uid,jid):
    j=s.one(c,"SELECT * FROM v06_jobs WHERE id=? AND reviewer=? AND status='completed'",(jid,uid))
    if not j:raise ValueError('완료된 본인 캠페인만 확인 가능')
    c.execute('INSERT INTO v07_rewards(jid,confirmed,amount) VALUES(?,?,?) ON CONFLICT(jid) DO NOTHING',(jid,s.stamp(),j['reward']))
def report(c,uid,target,reason):
    if uid==target or not s.one(c,'SELECT id FROM users WHERE id=?',(target,)) or not 1<=len(reason.strip())<=2000:raise ValueError('신고 내용 오류')
    s.lock_user(c,uid)
    if s.one(c,"SELECT id FROM v07_reports WHERE uid=? AND target=? AND status='open'",(uid,target)):raise ValueError('이미 접수된 신고')
    c.execute("INSERT INTO v07_reports(id,uid,target,reason,status,created) VALUES(?,?,?,?,'open',?)",(secrets.token_hex(16),uid,target,reason.strip(),s.stamp()))
def stats(c,uid):
    u=s.one(c,'SELECT role,plan FROM users WHERE id=?',(uid,));field='reviewer' if u['role']=='reviewer' else 'advertiser'
    rows=c.execute('SELECT j.*,r.confirmed,r.amount AS received FROM v06_jobs j LEFT JOIN v07_rewards r ON r.jid=j.id WHERE j.'+field+'=? ORDER BY j.id DESC',(uid,)).fetchall()
    return rows

def performance(c,uid,rows):
    """Derived metrics from internal campaign records and known counts only."""
    u=s.promo160.member(c,s.one(c,'SELECT id,role,plan FROM users WHERE id=?',(uid,)));role=u['role'];plan=u['plan']
    done=[r for r in rows if r['status']=='completed'];total=len(rows); result={'total':total,'done':len(done),'completion':round(100*len(done)/total,1) if total else None}
    if not p.paid(plan):return result
    by_month={}
    for r in rows:
        month=str(r['created'])[:7]; m=by_month.setdefault(month,{'count':0,'completed':0,'reward':0,'received':0})
        m['count']+=1;m['completed']+=r['status']=='completed';m['reward']+=r['reward'] if r['status']=='completed' else 0;m['received']+=r['received'] or 0
    result['monthly']=sorted(by_month.items(),reverse=True)
    if role=='advertiser':
        result['competition']=[dict(r) for r in c.execute("SELECT c.id,c.title,c.capacity,COUNT(a.reviewer) AS applicants FROM campaigns c LEFT JOIN v05_applications a ON a.cid=c.id AND a.status<>'cancelled' WHERE c.owner=? GROUP BY c.id,c.title,c.capacity ORDER BY c.id DESC",(uid,)).fetchall()]
    else:
        result['competition']=[dict(r) for r in c.execute('SELECT e.title,e.capacity,e.applicants FROM external_favorites f JOIN external_campaigns e ON e.url=f.url WHERE f.uid=? AND e.'+ACTIVE_SOURCE+' AND e.hidden=0 AND e.capacity>0 AND e.applicants IS NOT NULL ORDER BY e.title',(uid,)).fetchall()]
    if p.premium(plan):
        field='reviewer' if role=='advertiser' else 'advertiser';partners={}
        for r in done:partners[r[field]]=partners.get(r[field],0)+1
        result['repeat_partners']=sum(n>1 for n in partners.values());result['partners']=len(partners)
        result['unique_visitors']=s.count(c,'SELECT COUNT(DISTINCT viewer) AS n FROM v07_views WHERE target=?',(uid,))
        result['average_reward']=round(sum(r['reward'] for r in done)/len(done)) if done else None
    return result
