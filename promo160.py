"""Signup-only promotions. Paid and manual membership rows remain authoritative."""
from datetime import datetime
import re
import time
from flask import abort, redirect, render_template, request
from v05_policy import KST, tier

DAY = 86400
ROLES = {'reviewer':'리뷰어','advertiser':'광고주'}
BASE = 'https://review-lab.onrender.com/register?invite='


def now():
    return int(time.time())


def display(t, fmt='%Y-%m-%d %H:%M'):
    return datetime.fromtimestamp(t,KST).strftime(fmt)


def migrate(c):
    c.execute("""CREATE TABLE IF NOT EXISTS v160_events(
        code TEXT PRIMARY KEY, name TEXT NOT NULL, plan TEXT NOT NULL,
        reviewer INTEGER NOT NULL, advertiser INTEGER NOT NULL,
        starts BIGINT NOT NULL, ends BIGINT NOT NULL, capacity INTEGER NOT NULL,
        issued INTEGER NOT NULL DEFAULT 0, enabled INTEGER NOT NULL DEFAULT 1,
        revision INTEGER NOT NULL DEFAULT 1, CHECK(issued BETWEEN 0 AND capacity))""")
    c.execute("""CREATE TABLE IF NOT EXISTS v160_grants(
        uid BIGINT PRIMARY KEY, code TEXT NOT NULL REFERENCES v160_events(code),
        role TEXT NOT NULL, plan TEXT NOT NULL, badge TEXT NOT NULL,
        granted BIGINT NOT NULL, expires BIGINT NOT NULL)""")
    c.execute('CREATE INDEX IF NOT EXISTS v160_history ON v160_grants(code,granted)')
    start = now()
    c.execute("""INSERT INTO v160_events(code,name,plan,reviewer,advertiser,starts,ends,capacity)
                 VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(code) DO NOTHING""",
              ('NEIGHBOR','블로그 이웃 오픈 기념','PREMIUM',30,60,start,start+30*DAY,50))


def member(c,u):
    if not u:
        return u
    grant = c.execute('SELECT * FROM v160_grants WHERE uid=?',(u['id'],)).fetchone()
    voucher=c.execute("SELECT plan,ends FROM v183_voucher WHERE uid=? AND state='사용' AND ends>? ORDER BY ends DESC LIMIT 1",(u['id'],now())).fetchone()
    if voucher and (not grant or grant['expires']<=now() or tier(voucher['plan'])>tier(grant['plan'])):
        grant=dict(plan=voucher['plan'],expires=voucher['ends'],badge='친구 초대')
    if not grant:
        return u
    active = grant['expires']>now()
    d = dict(u)
    d.update(event_badge=grant['badge'],event_plan=grant['plan'],event_until=display(grant['expires']),
             event_active=active,base_plan=u['plan'])
    if active and tier(grant['plan'])>tier(u['plan']):
        d['plan'] = grant['plan']
    return d


def code_of(value):
    value = value.strip().upper()
    if not re.fullmatch('[A-Z0-9_-]{3,32}',value):
        raise ValueError('초대코드를 확인해 주세요.')
    return value


def event(c,code):
    row = c.execute('SELECT * FROM v160_events WHERE code=?',(code_of(code),)).fetchone()
    if not row:
        raise ValueError('등록되지 않은 초대코드입니다.')
    return dict(row)


def reason(e,t):
    if not e['enabled']:
        return '중단된 이벤트입니다.'
    if t < e['starts']:
        return '아직 시작하지 않은 이벤트입니다.'
    if t >= e['ends']:
        return '종료된 이벤트입니다.'
    if e['issued']>=e['capacity']:
        return '선착순 인원이 마감되었습니다.'
    return ''


def redeem(c,uid,role,value):
    # Called only inside the new-user transaction. Serialize all roles on one row.
    code = code_of(value)
    c.execute('UPDATE v160_events SET issued=issued WHERE code=?',(code,))
    e = event(c,code)
    t = now()
    error = reason(e,t)
    if error:
        raise ValueError(error)
    if role not in ROLES or not e[role]:
        raise ValueError('이 회원 유형은 지급 대상이 아닙니다.')
    if c.execute('SELECT uid FROM v160_grants WHERE uid=?',(uid,)).fetchone():
        raise ValueError('이미 지급된 계정입니다.')
    if c.execute('UPDATE v160_events SET issued=issued+1 WHERE code=? AND issued<capacity',
                 (code,)).rowcount != 1:
        raise ValueError('선착순 인원이 마감되었습니다.')
    c.execute('INSERT INTO v160_grants(uid,code,role,plan,badge,granted,expires) VALUES(?,?,?,?,?,?,?)',
              (uid,code,role,e['plan'],e['name']+' · 얼리버드',t,t+DAY*e[role]))


def preview(c,raw):
    try:
        e = event(c,raw)
    except ValueError as exc:
        return str(exc)
    error = reason(e,now())
    if error:
        return error
    terms = ' · '.join(f"{label} {e[k]}일" for k,label in ROLES.items() if e[k])
    return (f"{e['name']} | {e['plan']} 무료 · {terms} · 합산 {e['capacity']}명 중 "
            f"{e['capacity']-e['issued']}자리 남음 · {display(e['ends'])}까지 (한국 시간). "
            "가입 완료 순으로 확정됩니다. 카드 등록·자동 결제 없음. 종료 후 기존 등급 적용, 기념 배지 유지.")


def configure(c,f):
    code = code_of(f.get('code',''))
    action = f.get('action')
    if action not in ('create','edit','stop','start'):
        abort(400)
    if action!='create':
        c.execute('UPDATE v160_events SET issued=issued WHERE code=?',(code,))
        old = event(c,code)
        if f.get('revision')!=str(old['revision']):
            raise ValueError('설정이 변경되었습니다. 새로고침 후 다시 시도하세요.')
    if action in ('stop','start'):
        c.execute('UPDATE v160_events SET enabled=?, revision=revision+1 WHERE code=?',
                  (int(action=='start'),code))
        return
    name = f.get('name','').strip()
    plan = f.get('plan')
    try:
        capacity,reviewer,advertiser = [int(f.get(k,'')) for k in ('capacity','reviewer','advertiser')]
        starts,ends = [int(datetime.strptime(f.get(k,''),'%Y-%m-%dT%H:%M').replace(tzinfo=KST).timestamp())
                       for k in ('starts','ends')]
    except (ValueError,OverflowError,OSError):
        raise ValueError('기간과 인원을 확인해 주세요.') from None
    if not 1<=len(name)<=48 or plan not in ('PRO','PREMIUM') or not 1<=capacity<=100000:
        raise ValueError('이벤트명·등급·인원을 확인해 주세요.')
    if not 0<=reviewer<=365 or not 0<=advertiser<=365 or not (reviewer or advertiser) or starts>=ends:
        raise ValueError('지급 일수 또는 이벤트 기간이 올바르지 않습니다.')
    values = (name,plan,reviewer,advertiser,starts,ends,capacity,code)
    if action=='create':
        if c.execute("""INSERT INTO v160_events(name,plan,reviewer,advertiser,starts,ends,capacity,code)
                        VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(code) DO NOTHING""",values).rowcount!=1:
            raise ValueError('이미 등록된 초대코드입니다.')
    else:
        if capacity<old['issued']:
            raise ValueError('이미 지급된 인원보다 적게 설정할 수 없습니다.')
        c.execute("""UPDATE v160_events SET name=?,plan=?,reviewer=?,advertiser=?,starts=?,ends=?,
                     capacity=?,revision=revision+1 WHERE code=?""",values)


def install(app,db,page,require,admin_allowed):
    @app.get('/invite/check')
    def invite160():
        with db() as c:
            message = preview(c,request.args.get('invite',''))
        return {'message':message},200,{'Cache-Control':'no-store'}

    @app.get('/my/event')
    def benefit160():
        u = require()
        return page("""<h1>내 가입 혜택</h1><section>{% if u.event_badge %}
        <b>✦ {{u.event_badge}}</b><p>{{u.event_plan}} 무료 체험 · {{'이용 중' if u.event_active else '종료'}}</p>
        <p>만료 {{u.event_until}} (한국 시간) · 이벤트 자동 결제 없음</p>
        <p>기본 등급 {{u.base_plan}} · 현재 이용 등급 {{u.plan}}</p>
        <p>무료 체험 종료 후 기념 배지는 유지됩니다. 별도로 신청한 유료 구독은 그대로 유지됩니다.</p>
        {% else %}지급된 가입 혜택이 없습니다.{% endif %}</section>""",u=u,seo153=None)

    @app.route('/admin/events',methods=['GET','POST'])
    def events160():
        if not admin_allowed(require()):
            abort(403)
        if request.method=='POST':
            try:
                with db() as c:
                    configure(c,request.form)
            except ValueError as exc:
                return page('<section>{{error}} <a href="/admin/events">이벤트 관리</a></section>',error=str(exc)),400
            return redirect('/admin/events',303)
        number = max(1,min(100000,request.args.get('page',1,type=int)))
        with db() as c:
            events = [dict(r) for r in c.execute('SELECT * FROM v160_events ORDER BY starts DESC').fetchall()]
            history = c.execute('SELECT * FROM v160_grants ORDER BY granted DESC,uid DESC LIMIT 51 OFFSET ?',
                                ((number-1)*50,)).fetchall()
            metrics = {r['code']:r for r in c.execute("""SELECT g.code,
                SUM(CASE WHEN g.expires>? THEN 1 ELSE 0 END) AS active,
                SUM(CASE WHEN EXISTS(SELECT 1 FROM campaigns a WHERE a.owner=g.uid)
                     OR EXISTS(SELECT 1 FROM v05_applications x WHERE x.reviewer=g.uid AND x.status<>'cancelled')
                     THEN 1 ELSE 0 END) AS engaged,
                SUM(CASE WHEN EXISTS(SELECT 1 FROM v07_orders o WHERE o.uid=g.uid AND o.status='paid')
                     THEN 1 ELSE 0 END) AS converted
                FROM v160_grants g GROUP BY g.code""",(now(),)).fetchall()}
        t = now()
        body = render_template('events160.html',events=events,history=history,metrics=metrics,
                               display=display,reason=reason,t=t,base=BASE,roles=ROLES,number=number)
        return page('{{body160|safe}}',body160=body,seo153=None),200,{'Cache-Control':'private, no-store'}
