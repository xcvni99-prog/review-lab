"""Public ad placements, viewable impressions and campaign attribution."""
from datetime import date, timedelta
import random
import re
import time

from flask import abort, redirect, request, session, url_for

import lab18
import v05_policy as policy
import v05_store as s
import v130_store as content

ACTIVE = """SELECT a.*,u.name FROM v05_ads a JOIN users u ON u.id=a.uid
 WHERE a.status='active' AND a.starts<=? AND a.ends>? AND u.public=1
 AND NOT EXISTS(SELECT 1 FROM ad195_pause p WHERE p.aid=a.id)"""


def live(c, aid):
    if not 0 < aid < 2**63:
        abort(404)
    row=s.one(c,ACTIVE+' AND a.id=?',(s.today(),s.today(),aid))
    if not row:
        abort(404)
    return row


def campaigns(c):
    return c.execute("""SELECT b.id,b.owner,b.category,b.title,b.region,d.kind,b.channel
        FROM campaigns b JOIN v05_campaigns m ON m.cid=b.id
        LEFT JOIN v170_details d ON d.cid=b.id
        WHERE m.status='open' AND m.opens<=? AND m.closes>=?
        ORDER BY b.id DESC""",(s.today(),s.today())).fetchall()


def cards(c, role='advertiser', category='', facet='', local=False):
    from organic190 import classify
    today=s.today()
    if category and category not in policy.CATEGORIES:
        return []
    args=[today,today,role]
    query=ACTIVE+' AND a.role=?'
    if category:
        query+=' AND a.category=?'
        args.append(category)
    rows=c.execute(query+' ORDER BY a.id',tuple(args)).fetchall()
    if not rows:
        return []
    listings={}
    if role=='advertiser':
        for row in campaigns(c):
            r=dict(row)
            if facet:
                tags=dict(classify(r))
                if facet=='/campaigns/category/cafe' and r['category']=='맛집':
                    tags.update(classify(dict(r,category='')))
                if facet not in tags:
                    continue
            listings.setdefault((r['owner'],r['category']),r)
    counts={r['aid']:r['views'] for r in c.execute('SELECT aid,views FROM ad192_day WHERE day=?',(today,)).fetchall()}
    groups={}
    for row in rows:
        ad=dict(row)
        ad['listing']=listings.get((ad['uid'],ad['category']))
        if (facet or local) and not ad['listing']:
            continue
        group=groups.setdefault(ad['category'],[])
        if len(group)<policy.AD_SLOTS[role]:
            group.append(ad)
    # Interleave categories and favour ads with fewer verified views today.
    def priority(ad):
        return counts.get(ad['id'],0),random.random()
    for group in groups.values():
        group.sort(key=priority)
    selected=[]
    for i in range(policy.AD_SLOTS[role]):
        selected.extend(sorted((g[i] for g in groups.values() if len(g)>i),key=priority))
    selected=content.enrich_ads(c,selected[:6 if role=='advertiser' else 5])
    for ad in selected:
        if role=='reviewer':
            ad['badges']=lab18.badges(c,ad['uid'])
            ad['done']=s.count(c,"SELECT COUNT(*) AS n FROM v06_jobs WHERE reviewer=? AND status='completed'",(ad['uid'],))
    return selected


def contextual(c):
    path=request.path
    if path in ('/brands/guide','/research/recruit','/research/marketing'):
        return cards(c,'reviewer')
    if path in ('/research/apply','/research/start','/campaigns','/campaigns/active'):
        return cards(c,local=True)
    if path=='/research/delivery':
        path='/campaigns/type/delivery'
    if path.startswith(('/campaigns/category/','/campaigns/region/','/campaigns/type/','/campaigns/channel/')):
        return cards(c,facet=path)
    return []


def track(c,ad,metric,account,admin_allowed):
    agent=request.user_agent.string
    if (not agent or re.search('bot|spider|crawler|preview|headless|curl|wget',agent,re.I)
            or admin_allowed(account) or (account and account['id']==ad['uid'])):
        return False
    now=int(time.time())
    key=f"{ad['id']}-{metric}"
    recent={k:t for k,t in session.get('seen195',{}).items() if now-t<1800}
    if key in recent:
        return False
    recent[key]=now
    session['seen195']=dict(sorted(recent.items(),key=lambda x:x[1])[-50:])
    if metric not in ('views','profiles','visits','applies'):
        raise ValueError('invalid ad metric')
    c.execute(f"""INSERT INTO ad192_day(aid,day,{metric}) VALUES(?,?,1)
        ON CONFLICT(aid,day) DO UPDATE SET {metric}=ad192_day.{metric}+1""",(ad['id'],s.today()))
    if metric!='applies':
        column='impressions' if metric=='views' else 'clicks'
        c.execute(f'UPDATE v05_ads SET {column}={column}+1 WHERE id=?',(ad['id'],))
    return True


def conversion(c,u,cid,admin_allowed):
    ref=session.get('ad195')
    if not ref or ref[1]!=cid or time.time()-ref[2]>1800:
        return
    ad=s.one(c,"""SELECT a.* FROM v05_ads a JOIN campaigns b ON b.owner=a.uid
        WHERE a.id=? AND b.id=? AND b.category=a.category""",(ref[0],cid))
    if ad:
        track(c,ad,'applies',u,admin_allowed)
    session.pop('ad195',None)


def install(app,db,page,user,require,admin_allowed):
    @app.post('/ads/<int:aid>/view')
    def view195(aid):
        u=user()
        with db() as c:
            track(c,live(c,aid),'views',u,admin_allowed)
        return '',204

    @app.get('/ads/<int:aid>/campaign/<int:cid>')
    def campaign195(aid,cid):
        u=user()
        with db() as c:
            ad=live(c,aid)
            if ad['role']!='advertiser' or not any(
                    r['id']==cid and r['owner']==ad['uid'] and r['category']==ad['category'] for r in campaigns(c)):
                abort(404)
            if track(c,ad,'visits',u,admin_allowed):
                session['ad195']=[aid,cid,int(time.time())]
        return redirect('/campaign/'+str(cid))

    @app.get('/ads/results')
    @app.route('/admin/ads/results',methods=['GET','POST'])
    def results195():
        u=require()
        manager=request.path.startswith('/admin/')
        if manager and not admin_allowed(u):
            abort(403)
        with db() as c:
            if request.method=='POST':
                if not manager:
                    abort(403)
                adjust(c)
                return redirect('/admin/ads/results')
            data=report(c,None if manager else u['id'])
        return page('{% include "results195.html" %}',manager=manager,**data),200,{'Cache-Control':'private, no-store'}


def adjust(c):
    f=request.form
    op=f.get('op')
    if op=='cap':
        role,category,n=f.get('role'),f.get('category'),f.get('slots',type=int)
        if role not in policy.AD_SLOTS or category not in policy.CATEGORIES or not n or not 1<=n<=policy.AD_SLOTS[role]:
            abort(400)
        s.ad_lock(c,role,category)
        booked=c.execute("""SELECT starts,ends FROM v05_ads WHERE role=? AND category=?
            AND status IN ('active','pending') AND ends>?""",(role,category,s.today())).fetchall()
        changes=[]
        for row in booked:
            changes.extend([(max(row['starts'],s.today()),1),(row['ends'],-1)])
        count=0
        for _,delta in sorted(changes):
            count+=delta
            if count>n:
                abort(409,'예약된 수보다 정원을 줄일 수 없습니다.')
        c.execute("""INSERT INTO ad191_cap VALUES(?,?,?) ON CONFLICT(role,category)
            DO UPDATE SET slots=excluded.slots""",(role,category,n))
        return
    aid=f.get('aid',type=int)
    if op not in ('pause','resume') or not aid or not 0<aid<2**63:
        abort(400)
    row=s.one(c,'SELECT role,category FROM v05_ads WHERE id=?',(aid,))
    if not row:
        abort(404)
    s.ad_lock(c,row['role'],row['category'])
    if not s.one(c,"SELECT id FROM v05_ads WHERE id=? AND status='active' AND ends>? AND paid_at<>''",(aid,s.today())):
        abort(409)
    if op=='pause':
        c.execute('INSERT INTO ad195_pause VALUES(?) ON CONFLICT(aid) DO NOTHING',(aid,))
    else:
        c.execute('DELETE FROM ad195_pause WHERE aid=?',(aid,))


def report(c,uid):
    today=s.today()
    where='' if uid is None else ' WHERE a.uid=?'
    args=() if uid is None else (uid,)
    rows=[dict(r) for r in c.execute("""SELECT a.*,u.name,p.aid AS paused FROM v05_ads a
        JOIN users u ON u.id=a.uid LEFT JOIN ad195_pause p ON p.aid=a.id"""+where+' ORDER BY a.id DESC',args).fetchall()]
    ads={a['id']:a for a in rows}
    for a in rows:
        a.update(daily=[],views=0,profiles=0,visits=0,applies=0,net=0,
                 remaining=max(0,(date.fromisoformat(a['ends'])-date.fromisoformat(max(today,a['starts']))).days))
        if uid is not None:
            a['renew']=url_for('v111_ad_preview',category=a['category'],days=a['days'],starts=max(today,a['ends']) if a['status'] in ('pending','active') else today)
    for d in c.execute("""SELECT d.* FROM ad192_day d JOIN v05_ads a ON a.id=d.aid"""+where+' ORDER BY d.day DESC',args).fetchall():
        a=ads[d['aid']]
        a['daily'].append(d)
        for k in ('views','profiles','visits','applies'):
            a[k]+=d[k]
    result=dict(results=rows,today=today)
    if uid is not None:
        return result
    buyers={}
    for pay in c.execute("""SELECT r.aid,SUM(p.amount-p.refunded) AS net FROM rl_payments p
            JOIN rl_ad_refs r ON r.ref=p.ref GROUP BY r.aid""").fetchall():
        a=ads.get(pay['aid'])
        if a:
            a['net']=pay['net']
            if pay['net']>0:
                buyers[a['uid']]=buyers.get(a['uid'],0)+1
    caps={(r['role'],r['category']):r['slots'] for r in c.execute('SELECT * FROM ad191_cap').fetchall()}
    inventory=[]
    for role,limit in policy.AD_SLOTS.items():
        for category in policy.CATEGORIES:
            cap=caps.get((role,category),limit)
            group=[a for a in rows if a['role']==role and a['category']==category]
            current=[a for a in group if a['starts']<=today<a['ends']]
            sold=[a for a in current if a['status']=='active' and a['paid_at']]
            pending=sum(a['status']=='pending' for a in current)
            views=[sum(d['views'] for d in a['daily'] if d['day']==today) for a in sold if not a['paused']]
            inventory.append(dict(role=role,category=category,cap=cap,limit=limit,sold=len(sold),pending=pending,
                vacant=max(0,cap-sum(a['status'] in ('pending','active') for a in current)),
                net=sum(a['net'] for a in group),spread=max(views)-min(views) if len(views)>1 else None))
    return dict(**result,inventory=inventory,buyers=len(buyers),repeat=sum(n>1 for n in buyers.values()),
                revenue=sum(a['net'] for a in rows))
