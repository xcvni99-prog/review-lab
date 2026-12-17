"""Member-only discovery, personal activity and collaboration tools."""
import calendar
from datetime import date
import json
import secrets
from flask import abort, redirect, request
import campaign170
import v05_store as s
import v06_store as jobs
import v131_store as ext

def migrate(c):
    for definition in [
        "v171_pref(uid BIGINT PRIMARY KEY, area TEXT, topic TEXT, baseline BIGINT)",
        "v171_compare(uid BIGINT, ref TEXT, initial_count INTEGER, started TEXT, PRIMARY KEY(uid,ref))",
        "v172_track(uid BIGINT, url TEXT, state TEXT, due TEXT, fee INTEGER, paid INTEGER, PRIMARY KEY(uid,url))",
        "v173_request(jid BIGINT PRIMARY KEY, sender BIGINT, due TEXT, prior TEXT, status TEXT)",
        "v174_links(uid BIGINT PRIMARY KEY, code TEXT UNIQUE)",
        "v174_refs(uid BIGINT PRIMARY KEY, inviter BIGINT, claimed BIGINT DEFAULT 0)",
    ]:
        c.execute("CREATE TABLE IF NOT EXISTS "+definition)

def matches(c,u):
    pref=s.one(c,'SELECT * FROM v171_pref WHERE uid=?',(u['id'],))
    area,topic=(pref['area'],pref['topic']) if pref else (u['region'] or '',u['category'] or '')
    if not (area or topic):
        return pref,[]
    sql="""SELECT a.*,d.channels FROM campaigns a JOIN v05_campaigns m ON a.id=m.cid
           LEFT JOIN v170_details d ON d.cid=a.id
           WHERE m.status='open' AND m.opens<=? AND m.closes>=?"""
    args=[s.today(),s.today()]
    for col,value in [('region',area),('category',topic)]:
        if value:
            sql+=f" AND a.{col} LIKE ? ESCAPE '!'"
            args.append('%'+value.replace('!','!!').replace('%','!%').replace('_','!_')+'%')
    return pref,c.execute(sql+' ORDER BY a.id DESC LIMIT 30',args).fetchall()

def listing(c,ref):
    if ref.isascii() and ref.isdigit() and len(ref)<=18:
        r=s.one(c,"""SELECT a.*,m.benefit,m.closes AS deadline,a.reward AS fee,
            (SELECT COUNT(*) FROM v05_applications b WHERE b.cid=a.id AND b.status<>'cancelled') AS applicants
            FROM campaigns a LEFT JOIN v05_campaigns m ON m.cid=a.id
            WHERE a.id=? AND (m.opens IS NULL OR m.opens<=?)""",(int(ref),s.today()))
        if r:
            return dict(r,url='/campaign/'+ref,source='직접 모집')
    else:
        return ext.lookup(c,ref)

def install(app,db,page,require):
    def view(tab,**data):
        return page('{% include "workspace17.html" %}',tab17=tab,**data)

    @app.route('/discover',methods=['GET','POST'])
    def discover17():
        u=require()
        uid=u['id']
        with db() as c:
            if request.method=='POST':
                f=request.form
                s.lock_user(c,uid)
                if 'area' in f:
                    last=s.one(c,'SELECT MAX(id) AS last FROM campaigns')['last'] or 0
                    c.execute("""INSERT INTO v171_pref VALUES(?,?,?,?) ON CONFLICT(uid) DO UPDATE SET
                        area=excluded.area,topic=excluded.topic,baseline=excluded.baseline""",
                        (uid,f['area'].strip()[:60],f.get('topic','').strip()[:60],last))
                elif 'remove' in f:
                    c.execute('DELETE FROM v171_compare WHERE uid=? AND ref=?',(uid,f['remove']))
                else:
                    ref=f['ref']
                    row=listing(c,ref)
                    if not row or (ref.isdigit() and str(int(ref))!=ref):abort(404)
                    if not s.one(c,'SELECT ref FROM v171_compare WHERE uid=? AND ref=?',(uid,ref)):
                        if s.count(c,'SELECT COUNT(*) AS n FROM v171_compare WHERE uid=?',(uid,))>=4:
                            return redirect('/discover?full=1')
                        c.execute('INSERT INTO v171_compare VALUES(?,?,?,?)',(uid,ref,row['applicants'],s.today()))
                return redirect('/discover')
            pref,rows=matches(c,u)
            compared=[(item,listing(c,item['ref'])) for item in c.execute(
                'SELECT * FROM v171_compare WHERE uid=? ORDER BY started,ref',(uid,)).fetchall()]
        return view('discover',u=u,pref=pref,rows=rows,compared=compared)

    @app.route('/activity',methods=['GET','POST'])
    def activity17():
        u=require()
        uid=u['id']
        states=['관심','신청','미선정','선정','제출','완료','취소']
        try:
            month=date.fromisoformat(request.args.get('month',s.today()[:7])+'-01')
        except ValueError:abort(400)
        with db() as c:
            if request.method=='POST':
                f=request.form
                url=f['url']
                if 'remove' in f:
                    c.execute('DELETE FROM v172_track WHERE uid=? AND url=?',(uid,url))
                else:
                    row=ext.lookup(c,url)
                    if not row:abort(404)
                    if 'state' not in f:
                        c.execute("""INSERT INTO v172_track VALUES(?,?,?,?,?,0) ON CONFLICT(uid,url) DO NOTHING""",
                                  (uid,url,states[0],'',row['fee']))
                    else:
                        fee=f.get('fee',type=int)
                        due=f.get('due','')
                        if f['state'] not in states or (f.get('fee') and (fee is None or not 0<=fee<=2147483647)):abort(400)
                        try:
                            if due:due=date.fromisoformat(due).isoformat()
                        except ValueError:abort(400)
                        c.execute('UPDATE v172_track SET state=?,due=?,fee=?,paid=? WHERE uid=? AND url=?',
                                  (f['state'],due,fee,int('paid' in f),uid,url))
                return redirect('/activity?month='+month.isoformat()[:7])
            jobs.sync_applications(c,uid)
            history=c.execute("""SELECT j.*,(SELECT MIN(created) FROM v06_submissions b WHERE b.jid=j.id) AS first_post
                FROM v06_jobs j WHERE j.reviewer=? OR j.advertiser=? ORDER BY j.id DESC""",(uid,uid)).fetchall()
            tracked=[(r,ext.lookup(c,r['url'])) for r in c.execute('SELECT * FROM v172_track WHERE uid=? ORDER BY due,url',(uid,)).fetchall()]
        done=[r for r in history if r['status']=='completed']
        rated=[r for r in done if r['due'] and r['first_post']]
        timely=sum(r['first_post'][:10]<=r['due'] for r in rated)
        events={}
        totals=[0,0,0,0]
        for r in history:
            if r['status']!='cancelled' and r['due'].startswith(month.isoformat()[:7]):
                events.setdefault(int(r['due'][-2:]),[]).append(r['title'])
                totals[0]+=1
                totals[1]+=int(r['status']=='completed')
        for i,r in tracked:
            if r and i['state'] not in ('취소','미선정') and i['due'].startswith(month.isoformat()[:7]):
                events.setdefault(int(i['due'][-2:]),[]).append('외부 · '+r['title'])
                totals[2]+=1
                if i['state'] in ('선정','제출','완료') and not i['paid']:totals[3]+=i['fee'] or 0
        return view('activity',u=u,states=states,history=history,tracked=tracked,done=len(done),rated=len(rated),
                    timely=timely,month=month.isoformat()[:7],events=events,totals=totals,
                    weeks=calendar.monthcalendar(month.year,month.month))

    @app.get('/terms/<int:cid>')
    def terms17(cid):
        u=require()
        uid=u['id']
        with db() as c:
            owner=s.one(c,'SELECT id FROM campaigns WHERE id=? AND owner=?',(cid,uid))
            if not owner and not s.one(c,'SELECT cid FROM v05_applications WHERE cid=? AND reviewer=?',(cid,uid)):abort(404)
            people=c.execute("""SELECT a.reviewer,a.status,u.name,u.public,u.visitors,u.channel,u.category,u.region
                FROM v05_applications a JOIN users u ON u.id=a.reviewer WHERE a.cid=? AND a.status<>'cancelled'
                ORDER BY a.created DESC""",(cid,)).fetchall() if owner else []
            query='SELECT * FROM v173_terms WHERE cid=?'
            args=[cid]
            if not owner:
                query+=' AND reviewer IN (0,?)'
                args.append(uid)
            records=[(r,json.loads(r['payload'])) for r in c.execute(query+' ORDER BY recorded DESC',args).fetchall()]
        labels=dict(title='제목',category='분야',channel='채널',region='지역',minimum='최소 방문자',reward='원고료',
            capacity='모집',opens='시작',closes='마감',benefit='혜택',conditions='조건',description='설명',
            kind='유형',channels='채널 목록',mode='채널 조건',keywords='키워드',mission='미션',venue='장소',
            expenses='부담금',value='상당액',photos='사진 수',videos='영상 수',words='글자 수',images='사진 주소')
        labels.update(campaign170.SCHEDULE)
        return view('terms',owner=owner,people=people,records=records,labels=labels)

    @app.route('/schedule/<int:jid>',methods=['GET','POST'])
    def schedule17(jid):
        uid=require()['id']
        with db() as c:
            try:j=jobs.job(c,uid,jid,request.method=='POST')
            except ValueError:abort(404)
            target=j['reviewer'] if uid==j['advertiser'] else j['advertiser']
            item=s.one(c,'SELECT * FROM v173_request WHERE jid=?',(jid,))
            if request.method=='POST':
                if j['status'] not in ('working','revision'):abort(409)
                action=request.form['action']
                if action=='propose':
                    if item and item['status']=='대기' and item['prior']==j['due']:abort(409)
                    try:due=date.fromisoformat(request.form['due']).isoformat()
                    except ValueError:abort(400)
                    if due<s.today() or due==j['due']:abort(400)
                    c.execute("""INSERT INTO v173_request VALUES(?,?,?,?,?) ON CONFLICT(jid) DO UPDATE SET
                        sender=excluded.sender,due=excluded.due,prior=excluded.prior,status=excluded.status""",
                        (jid,uid,due,j['due'],'대기'))
                    label='일정 제안'
                else:
                    if not item or item['status']!='대기' or item['prior']!=j['due'] or item['due']!=request.form.get('due'):abort(409)
                    if (uid==item['sender'] and action!='withdraw') or (uid!=item['sender'] and action not in ('accept','reject')):abort(403)
                    due=item['due']
                    if action=='accept':
                        if due<s.today():abort(400)
                        c.execute('UPDATE v06_jobs SET due=? WHERE id=?',(due,jid))
                    label={'accept':'수락','reject':'거절','withdraw':'철회'}[action]
                    c.execute('UPDATE v173_request SET status=? WHERE jid=?',(label,jid))
                jobs.event(c,jid,uid,label,due)
                return redirect('/schedule/'+str(jid))
        return view('schedule',item=item,j=j,target=target,uid=uid,today=s.today())

    @app.route('/friends',methods=['GET','POST'])
    def friends17():
        uid=require()['id']
        with db() as c:
            if request.method=='POST':
                s.lock_user(c,uid)
                c.execute("""INSERT INTO v174_links VALUES(?,?) ON CONFLICT(uid) DO NOTHING""",
                          (uid,secrets.token_urlsafe(18)))
                if 'claim' in request.form:
                    # Only completed direct collaborations with an independent counterparty qualify.
                    rewarded=s.count(c,"SELECT COUNT(*) AS n FROM v174_refs WHERE inviter=? AND claimed>0",(uid,))
                    if rewarded<3:
                        eligible=s.one(c,"""SELECT r.uid FROM v174_refs r JOIN v06_jobs j
                            ON (r.uid=j.advertiser OR r.uid=j.reviewer)
                            JOIN v05_applications a ON a.cid=j.cid AND a.reviewer=j.reviewer
                            WHERE r.inviter=? AND r.claimed=0 AND j.advertiser<>? AND j.reviewer<>?
                            AND j.status='completed' AND a.status='completed'
                            AND EXISTS(SELECT 1 FROM v06_submissions b WHERE b.jid=j.id)
                            ORDER BY r.uid LIMIT 1""",(uid,uid,uid))
                        if eligible:
                            c.execute('UPDATE v174_refs SET claimed=? WHERE uid=? AND claimed=0',
                                      (s.promo160.now(),eligible['uid']))
                return redirect('/friends')
            link=s.one(c,'SELECT code FROM v174_links WHERE uid=?',(uid,))
            stats=s.one(c,"""SELECT COUNT(*) AS total,SUM(CASE WHEN claimed>0 THEN 1 ELSE 0 END) AS earned
                        FROM v174_refs WHERE inviter=?""",(uid,))
        url='https://review-lab.onrender.com/register?ref='+link['code'] if link else ''
        return view('friends',url=url,stats=stats)


def refer(c,uid,code):
    if not code:return
    owner=s.one(c,'SELECT uid FROM v174_links WHERE code=?',(code,))
    if not owner or owner['uid']==uid:raise ValueError('친구 초대 링크를 확인하세요.')
    c.execute('INSERT INTO v174_refs(uid,inviter) VALUES(?,?)',(uid,owner['uid']))
