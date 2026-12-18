"""Direct campaigns. No new storage or third-party sharing service."""
import re
import campaign170
from datetime import timedelta, date, datetime, timezone
from urllib.parse import urlencode
from flask import Response, abort, render_template, request
from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
import v05_store as store
import v05_policy as policy
import payment_checkout as checkout

RESUME = '/campaign/new?resume=1'


def safe_return(value):
    if value in (RESUME, '/admin/seo') or re.fullmatch(r'/campaign/[1-9][0-9]{0,17}', value or ''):
        return value
    return checkout.safe_return(value)


def auth_url(path, destination, role=None):
    target = safe_return(destination)
    if target.startswith('/campaign/') and path in ('/login', '/register'):
        role = 'advertiser' if target == RESUME else 'reviewer'
        return path + '?' + urlencode({'next': target, 'role': role})
    return checkout.auth_url(path, destination, role)


def cards(c, filters, full=False, groups=None, reviewer=False, summary=None):
    today = store.today()
    order=filters.get('sort','')
    sql = """SELECT a.*,m.closes,m.benefit,d.payload,
             (SELECT COUNT(*) FROM v05_applications b WHERE b.cid=a.id AND b.status<>'cancelled') AS applicants,
             (SELECT COUNT(*) FROM v05_applications b WHERE b.cid=a.id AND b.status<>'cancelled' AND b.created>=?) AS surge
             FROM campaigns a LEFT JOIN v170_details d ON a.id=d.cid
             LEFT JOIN v05_campaigns m ON m.cid=a.id
             WHERE (m.cid IS NULL OR (m.status='open' AND m.opens<=? AND m.closes>=?))"""
    args = [(datetime.now(store.KST)-timedelta(days=1)).isoformat(),today, today]
    if order=='starter':
        sql+=' AND a.minimum=0'
    if filters.get('kind'):
        sql+=' AND d.kind=?'
        args.append(filters['kind'][:30])
    q = filters.get('q','').strip()[:100]
    def like(word):
        return '%' + word.replace('!', '!!').replace('%','!%').replace('_','!_') + '%'
    for word in q.split():
        sql += " AND (a.title LIKE ? ESCAPE '!' OR a.category LIKE ? ESCAPE '!' OR a.region LIKE ? ESCAPE '!')"
        args.extend([like(word)]*3)
    for key in ('region','district','channel','category'):
        if filters.get(key):
            column = 'region' if key == 'district' else key
            if key=='channel':
                sql+=" AND COALESCE(d.channels,a.channel) LIKE ? ESCAPE '!'"
            else:sql += f" AND a.{column} LIKE ? ESCAPE '!'"
            args.append(like(filters[key][:100]))
    if filters.get('paid_only') == '1' or filters.get('tab') == 'paid':
        sql += ' AND a.reward>0'
    if filters.get('mode') == 'paid':
        sql += ' AND a.reward>0'
    sql+=' ORDER BY '+{'popular':'applicants DESC,','rapid':'surge DESC,'}.get(order,'')
    sql += """ CASE WHEN EXISTS (SELECT 1 FROM users u WHERE u.id=a.owner
              AND (u.plan='PREMIUM' OR EXISTS (SELECT 1 FROM (SELECT uid,plan,expires FROM v160_grants UNION ALL SELECT uid,plan,ends AS expires FROM v183_voucher WHERE state='사용') g WHERE g.uid=u.id AND g.plan='PREMIUM' AND g.expires>?))) THEN 0 ELSE 1 END,a.id DESC LIMIT ? OFFSET ?"""
    page = max(1,min(request.args.get('page',1,type=int),10000)) if full else 1
    size = 24 if full else 3
    rows = c.execute(sql,args+[store.promo160.now(),size+1,(page-1)*size]).fetchall()
    if summary is not None:
        summary['has_results'] = bool(rows)
    params = {k:filters[k][:100] for k in ('q','region','channel','district','category','paid_only','mode','tab','kind','sort') if filters.get(k)}
    def link(n):
        return '/direct?' + urlencode(dict(params,page=n))
    now = datetime.now(timezone.utc)
    def recent(item):
        try:
            stamp = datetime.fromisoformat(str(item['created']))
        except ValueError:
            return False
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return timedelta(0) <= now-stamp < timedelta(days=1)
    return render_template('direct150.html', items=campaign170.cards(rows[:size],today),choices17={"kind":campaign170.KINDS,"channel":campaign170.CHANNELS},groups=groups,reviewer153=reviewer,full=full,q=q,recent=recent,
                           next_page=link(page+1) if len(rows)>size else None,
                           prev_page=link(page-1) if page>1 else None,more=link(1),
                           soon=(date.fromisoformat(today)+timedelta(days=3)).isoformat())


def related(c, filters):
    if filters.get('source') or filters['tab'] not in ('all','paid') or any(filters.get(k) for k in
        ('kind','include','exclude','fee_min','fee_max','deadline_days','ratio_max',
         'capacity_min','applicants_max','under_only','known_ratio')):
        return ''
    return cards(c,filters)


def remaining(c,u):
    cap = policy.limit(u['plan'],'campaign')
    start,end = policy.month_bounds()
    used = store.count(c,'SELECT COUNT(*) AS n FROM campaigns WHERE owner=? AND created>=? AND created<?',
                       (u['id'],start,end))
    return '무제한' if cap is None else f'{max(0,cap-used)}건'


def qr(c,cid):
    row = store.one(c,'SELECT * FROM campaigns WHERE id=?',(cid,))
    meta = store.one(c,'SELECT * FROM v05_campaigns WHERE cid=?',(cid,))
    if not store.campaign_open(row,meta):
        abort(404)
    code = QRCode(5,QRErrorCorrectLevel.M)
    code.addData(f'https://review-lab.onrender.com/campaign/{cid}?src=qr')
    code.make()
    n = code.getModuleCount()
    dots = ''.join(f'M{x+4} {y+4}h1v1h-1z' for y in range(n) for x in range(n) if code.isDark(y,x))
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {n+8} {n+8}" width="450" height="450" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/><path d="{dots}"/></svg>'
    return Response(svg,mimetype='image/svg+xml',headers={'Content-Disposition':f'attachment; filename=campaign-{cid}.svg'})
