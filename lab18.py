"""Campaign media, verification, discovery, referral vouchers and repeat recruitment."""
import calendar
import hashlib
import io
import json
import secrets
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit
from flask import request, abort, redirect, Response
from PIL import Image, ImageOps
import v05_store as s
import v05_policy as policy
import v06_store as jobs
import promo160
import campaign170

def migrate(c):
    for spec in [
        'v180_config(id INTEGER PRIMARY KEY, capacity BIGINT, proof INTEGER, rewards INTEGER)',
        'v180_media(id TEXT PRIMARY KEY, owner BIGINT, data BYTEA, size INTEGER)',
        'v181_check(id TEXT PRIMARY KEY, uid BIGINT, kind TEXT, identity TEXT, url TEXT, code TEXT, expires BIGINT, state TEXT, note TEXT, proof BYTEA, size INTEGER, created TEXT)',
        'v181_log(id TEXT, actor BIGINT, action TEXT, stamp TEXT)',
        'v182_interest(cid BIGINT, reviewer BIGINT, stamp TEXT, PRIMARY KEY(cid,reviewer))',
        'v182_pref(uid BIGINT PRIMARY KEY, prefs TEXT, reset_at TEXT)',
        'v183_voucher(id TEXT PRIMARY KEY, uid BIGINT, plan TEXT, days INTEGER, earned TEXT, start_at BIGINT, ends BIGINT, state TEXT)',
        'v184_series(id TEXT PRIMARY KEY, owner BIGINT, cid BIGINT, anchor TEXT, next_day TEXT, cycle TEXT, remaining INTEGER, seq INTEGER, settings TEXT, state TEXT)',
        'v184_round(series TEXT, seq INTEGER, cid BIGINT UNIQUE, PRIMARY KEY(series,seq))',
        'v184_contacts(owner BIGINT, reviewer BIGINT, flag TEXT, PRIMARY KEY(owner,reviewer))'
    ]:
        c.execute('CREATE TABLE IF NOT EXISTS '+spec)
    c.execute("CREATE UNIQUE INDEX IF NOT EXISTS valid181 ON v181_check(identity) WHERE state='승인'")
    c.execute("CREATE INDEX IF NOT EXISTS member181 ON v181_check(uid,state)")
    c.execute("CREATE INDEX IF NOT EXISTS upcoming184 ON v184_series(state,next_day)")
    c.execute('INSERT INTO v180_config VALUES(1,0,0,1) ON CONFLICT(id) DO NOTHING')

def config(c,lock=False):
    if lock:c.execute('UPDATE v180_config SET id=id WHERE id=1')
    return s.one(c,'SELECT * FROM v180_config WHERE id=1')

def usage(c):
    return sum(s.one(c,'SELECT SUM(size) AS n FROM '+table)['n'] or 0 for table in ('v180_media','v181_check'))

def encode(file,private=False):
    raw=file.stream.read(10485761)
    if len(raw)>10485760:raise ValueError('사진은 10MB 이하입니다.')
    try:
        with Image.open(io.BytesIO(raw),formats=['JPEG','PNG','WEBP']) as src:
            if src.width*src.height>20000000 or getattr(src,'is_animated',False):raise ValueError()
            src.thumbnail((1600,1600) if private else (1280,1280))
            img=ImageOps.exif_transpose(src).convert('RGB')
            img.info.clear()
            for q in ((86,74,60,45) if private else (86,76,66,62,60,58,55)):
                if not private and q<=62:
                    img.thumbnail((max(1,img.width*3//4),max(1,img.height*3//4)))
                out=io.BytesIO()
                img.save(out,'WEBP',quality=q)
                if out.tell()<=(750000 if private else 100000):return out.getvalue()
    except (ValueError,OSError,Image.DecompressionBombError,SyntaxError):
        pass
    raise ValueError('사진 형식 또는 크기를 확인하세요. JPG, PNG, WebP 단일 이미지로 등록하세요.')

def reserve(c,n):
    if (usage(c)+n)*100>=config(c)['capacity']*95:raise ValueError('무료 저장 한도 확인이 필요합니다. 이미지 주소를 이용하세요.')

def photos(c,cid,d):
    owner=s.one(c,'SELECT owner FROM campaigns WHERE id=?',(cid,))['owner']
    result=[]
    if any(k.startswith('upload') and (k not in ('upload0','upload1','upload2') or len(request.files.getlist(k))!=1) for k in request.files):
        raise ValueError('직접 등록 사진은 최대 세 장입니다.')
    old=campaign170.get(c,cid).get('images',[])
    if request.form.get('photo3') and (len(old)<4 or request.form['photo3']!=old[3]):
        raise ValueError('사진은 대표 1장과 상세 2장까지 등록할 수 있습니다.')
    for i in range(3):
        src=request.form.get('photo'+str(i),'').strip()
        file=request.files.get('upload'+str(i))
        if file:
            if not config(c)['capacity']:raise ValueError('사진 업로드 중지')
            data=encode(file)
            key=hashlib.sha256(str(owner).encode()+data).hexdigest()
            config(c,True)
            if not s.one(c,'SELECT id FROM v180_media WHERE id=?',(key,)):
                reserve(c,len(data))
                c.execute('INSERT INTO v180_media VALUES(?,?,?,?)',(key,owner,data,len(data)))
            src='/photo/'+key
        elif src.startswith('/photo/') and not s.one(c,'SELECT id FROM v180_media WHERE id=? AND owner=?',(src[7:],owner)):
            raise ValueError('사진 소유권 오류')
        if src:result.append(src)
    if len(old)>3 and 'remove_legacy' not in request.form:
        result.extend(old[3:])
    d['images']=result

def install(app,db,page,require,admin_allowed):
    def show(tab,**kw):
        return page('{% include "lab18.html" %}',section18=tab,**kw)
    def admin():
        u=require()
        if not admin_allowed(u):abort(403)
        return u['id']
    @app.before_request
    def size180():
        if request.method=='POST' and (request.path.startswith('/campaign/') or request.path=='/verify'):
            request.max_content_length=11*1048576 if request.path=='/verify' else 31*1048576

    @app.get('/photo/<key>')
    def photo180(key):
        with db() as c:r=s.one(c,'SELECT data FROM v180_media WHERE id=?',(key,))
        if not r:abort(404)
        return Response(bytes(r['data']),mimetype='image/webp',headers={'Cache-Control':'public,max-age=86400','X-Content-Type-Options':'nosniff'})

    @app.get('/photo-options')
    def options180():
        u=require('advertiser')
        with db() as c:
            cap=config(c)['capacity']
            return {'enabled':bool(u and cap and usage(c)*100<cap*95)}

    @app.route('/verify',methods=['GET','POST'])
    def verify181():
        u=require()
        uid=u['id']
        with db() as c:
            options=config(c)
            if request.method=='POST':
                f=request.form
                s.lock_user(c,uid)
                kind=f['kind']
                if kind=='withdraw':
                    c.execute("UPDATE v181_check SET state='철회',proof=NULL,size=0,url='',code='' WHERE uid=? AND id=? AND state='대기'",(uid,f['id']))
                    return redirect('/verify')
                now=promo160.now()
                if s.count(c,"SELECT COUNT(*) AS n FROM v181_check WHERE uid=? AND expires>? AND state='대기'",(uid,now))>=6:abort(429)
                code=secrets.token_hex(8)
                proof=None
                if kind=='사업자':
                    if u['role']!='advertiser' or not options['proof'] or not f.get('agree'):abort(403)
                    if any(not f.get(k,"").strip() for k in ("company","representative","address")):abort(400)
                    number=f['number'].replace('-','')
                    if not number.isascii() or not number.isdigit() or len(number)!=10:abort(400)
                    identity=hashlib.sha256(('biz:'+number).encode()).hexdigest()
                    url=' · '.join(f[k].strip()[:100] for k in ('company','representative','address'))
                    try:
                        proof=encode(request.files['proof'],True)
                        config(c,True)
                        reserve(c,len(proof))
                    except ValueError as exc:return page('<p>{{msg}}</p>',msg=str(exc)),400
                    code=''
                elif kind=='이메일':
                    if s.one(c,"SELECT id FROM v181_check WHERE uid=? AND kind=? AND (expires>? OR state='승인')",(uid,kind,now)):abort(429)
                    url=''
                    identity=hashlib.sha256(u['email'].lower().encode()).hexdigest()
                    try:
                        import v12_accounts
                        v12_accounts.send_reset(u['email'],code,verify=True)
                    except Exception:return page('현재 인증 메일을 보낼 수 없습니다.'),503
                elif kind=='SNS':
                    url=f['url'].strip()
                    try:identity=channel(url)
                    except ValueError:return page('지원 채널의 공개 프로필 주소를 입력하세요.'),400
                else:abort(400)
                if s.one(c,"SELECT id FROM v181_check WHERE identity=? AND (state='승인' OR (state='대기' AND expires>?))",(identity,now)):abort(409)
                c.execute("INSERT INTO v181_check VALUES(?,?,?,?,?,?,?,'대기','',?,?,?)",
                          (secrets.token_hex(12),uid,kind,identity,url,code,now+(1800 if kind=='이메일' else 86400 if kind=='SNS' else 604800),proof,len(proof or b''),s.stamp()))
                return redirect('/verify')
            rows=c.execute("SELECT id,kind,state,note,code,expires FROM v181_check WHERE uid=? ORDER BY created DESC",(uid,)).fetchall()
        return show('verify',u=u,rows=rows,options=options,now=promo160.now())

    @app.route('/verify/email',methods=['GET','POST'])
    def email181():
        uid=require()['id']
        if request.method=='GET':return show('email',code='')
        with db() as c:
            s.lock_user(c,uid)
            if not request.form.get('code'):abort(400)
            if not c.execute("UPDATE v181_check SET state='승인',code='' WHERE uid=? AND kind='이메일' AND state='대기' AND expires>? AND code=? RETURNING id",(uid,promo160.now(),request.form['code'])).fetchone():abort(400)
        return redirect('/verify')

    @app.get('/admin/verification/<key>/document')
    def document181(key):
        actor=admin()
        with db() as c:
            row=s.one(c,"SELECT proof FROM v181_check WHERE id=? AND kind='사업자' AND state='대기' AND expires>?",(key,promo160.now()))
            if not row:abort(404)
            c.execute('INSERT INTO v181_log VALUES(?,?,?,?)',(key,actor,'열람',s.stamp()))
        return Response(bytes(row['proof']),mimetype='image/webp',headers={'Cache-Control':'private,no-store','Cross-Origin-Resource-Policy':'same-origin'})

    @app.route('/admin/verification',methods=['GET','POST'])
    def manage181():
        actor=admin()
        with db() as c:
            if request.method=='POST':
                f=request.form
                config(c,True)
                if 'capacity' in f:
                    n=f.get('capacity',-1,type=int)
                    if not 0<=n<=100 or (n and not f.get('confirmed')):abort(400)
                    c.execute("UPDATE v180_config SET capacity=?,proof=?,rewards=? WHERE id=1",
                              (n*1048576,int(bool(n and f.get('proof'))),int('rewards' in f)))
                    return redirect('/admin/verification')
                key=f['id']
                action=f['action']
                if action=='지급 승인':
                    if not c.execute("UPDATE v183_voucher SET state='보관' WHERE id=? AND uid<>? AND state='검토' RETURNING uid",(key,actor)).fetchone():abort(409)
                elif action=='회수':
                    if not c.execute("UPDATE v183_voucher SET state='회수' WHERE id=? AND state<>'회수' RETURNING uid",(key,)).fetchone():abort(409)
                else:
                    row=s.one(c,"SELECT * FROM v181_check WHERE id=?",(key,))
                    if not row or row['uid']==actor or row['kind']=='이메일':abort(403)
                    if action=='취소':
                        if row['state']!='승인':abort(409)
                    elif action not in ('승인','보완','반려') or row['state']!='대기' or row['expires']<=promo160.now():abort(409)
                    if action=='승인' and s.one(c,"SELECT id FROM v181_check WHERE identity=? AND state='승인'",(row['identity'],)):abort(409)
                    c.execute("UPDATE v181_check SET state=?,note=?,proof=NULL,size=0,code='',url=CASE WHEN kind='사업자' THEN '' ELSE url END WHERE id=?",(action,f.get('note','')[:200],key))
                c.execute('INSERT INTO v181_log VALUES(?,?,?,?)',(key,actor,action,s.stamp()))
                return redirect('/admin/verification')
            rows=c.execute("SELECT id,uid,kind,url,state,code,created FROM v181_check WHERE kind<>'이메일' AND state IN ('대기','승인') ORDER BY created DESC").fetchall()
            month=s.today()[:7]
            stats=s.one(c,"""SELECT COUNT(*) AS total,SUM(CASE WHEN EXISTS(SELECT 1 FROM v06_jobs j
                WHERE j.cid IS NOT NULL AND j.status='completed' AND (j.reviewer=r.uid OR j.advertiser=r.uid)
                AND j.reviewer<>r.inviter AND j.advertiser<>r.inviter) THEN 1 ELSE 0 END) AS complete FROM v174_refs r""")
            issued=s.count(c,"SELECT COUNT(*) AS n FROM v183_voucher WHERE earned>=?",(month,))
            return show('admin',stats=stats,issued=issued,rows=rows,options=config(c),used=usage(c),logs=c.execute('SELECT * FROM v181_log ORDER BY stamp DESC LIMIT 80').fetchall(),
                        vouchers=c.execute('SELECT * FROM v183_voucher ORDER BY earned DESC LIMIT 100').fetchall())

    @app.route('/recommend',methods=['GET','POST'])
    def recommend182():
        u=require()
        uid=u['id']
        with db() as c:
            pref,reset=preferences(c,u)
            if request.method=='POST':
                if 'reset' in request.form:reset=s.stamp()
                else:
                    pref={k:request.form.get(k,'').strip()[:160] for k in LABELS}
                    pref.update(off='off' in request.form,consent='consent' in request.form)
                    if pref['fee'] and (not pref['fee'].isascii() or not pref['fee'].isdigit() or len(pref['fee'])>9):abort(400)
                c.execute("""INSERT INTO v182_pref VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET
                           prefs=excluded.prefs,reset_at=excluded.reset_at""",(uid,json.dumps(pref),reset))
                return redirect('/recommend')
            groups=recommend(c,u,True)
        return show('recommend',prefs=pref,labels=LABELS,groups=groups)

    @app.get('/friends/qr.svg')
    def qr183():
        from reportlab.graphics.barcode.qrencoder import QRCode,QRErrorCorrectLevel
        uid=require()['id']
        with db() as c:link=s.one(c,'SELECT code FROM v174_links WHERE uid=?',(uid,))
        if not link:abort(404)
        qr=QRCode(5,QRErrorCorrectLevel.M)
        qr.addData('https://review-lab.onrender.com/register?ref='+link['code'])
        qr.make()
        n=qr.getModuleCount()
        dots=''.join(f'M{x+4} {y+4}h1v1h-1z' for x in range(n) for y in range(n) if qr.isDark(y,x))
        return Response(f'<svg xmlns="http://www.w3.org/2000/svg" width="450" height="450" viewBox="0 0 {n+8} {n+8}"><rect width="100%" height="100%" fill="white"/><path d="{dots}"/></svg>',mimetype='image/svg+xml',headers={'Content-Disposition':'attachment; filename=invite.svg','Cache-Control':'private,no-store'})

    @app.route('/rewards',methods=['GET','POST'])
    def rewards183():
        u=require()
        uid=u['id']
        with db() as c:
            if request.method=='POST':
                user=s.lock_member(c,uid)
                if 'activate' in request.form:
                    if user['plan']!='FREE':abort(409)
                    now=promo160.now()
                    row=s.one(c,"SELECT * FROM v183_voucher WHERE uid=? AND id=? AND state='보관'",(uid,request.form['activate']))
                    if not row:abort(409)
                    c.execute("UPDATE v183_voucher SET start_at=?,ends=?,state='사용' WHERE id=?",(now,now+row['days']*86400,row['id']))
                else:
                    if not config(c,True)['rewards']:abort(409)
                    grant(c,user)
                return redirect('/rewards')
            rows=c.execute("SELECT * FROM v183_voucher WHERE uid=? ORDER BY earned DESC",(uid,)).fetchall()
            month=s.count(c,"SELECT COUNT(*) AS n FROM v183_voucher WHERE uid=? AND plan='PREMIUM' AND earned>=?",(uid,s.today()[:7]))
            progress=advertiser_progress(c,u) if u['role']=='advertiser' else None
        return show('rewards',progress=progress,month=month,rows=rows,u=u,now=promo160.now(),display=promo160.display)

    @app.before_request
    def scheduled184():
        if request.method=='GET' and request.path in ('/','/direct','/repeat'):
            with db() as c:
                if s.one(c,"SELECT id FROM v181_check WHERE state='대기' AND expires<=? LIMIT 1",(promo160.now(),)):
                    c.execute("UPDATE v181_check SET state='만료',proof=NULL,size=0,url='',code='' WHERE state='대기' AND expires<=?",(promo160.now(),))
                for row in c.execute("SELECT id FROM v184_series WHERE state='예약' AND next_day<=? ORDER BY next_day LIMIT 5",(s.today(),)).fetchall():
                    publish(c,row['id'])

    @app.route('/repeat',methods=['GET','POST'])
    def repeat184():
        u=require('advertiser')
        uid=u['id']
        preview=[]
        with db() as c:
            if request.method=='POST':
                f=request.form
                op=f['op']
                if op=='flag':
                    target=f.get('target',type=int)
                    if f['flag'] not in ('즐겨찾기','제외','일반') or not s.one(c,"SELECT id FROM v06_jobs WHERE advertiser=? AND reviewer=? AND status='completed'",(uid,target)):abort(403)
                    c.execute("INSERT INTO v184_contacts VALUES(?,?,?) ON CONFLICT(owner,reviewer) DO UPDATE SET flag=excluded.flag",(uid,target,f['flag']))
                    return redirect('/repeat')
                if op in ('중지','취소','예약'):
                    if op=='예약' and not policy.paid(u['plan']):abort(403)
                    if not c.execute("UPDATE v184_series SET state=? WHERE id=? AND owner=? AND state NOT IN ('완료','취소') RETURNING id",(op,f['id'],uid)).fetchone():abort(404)
                    return redirect('/repeat')
                if not policy.paid(u['plan']):abort(403)
                cid=f.get('cid',type=int)
                if not s.one(c,'SELECT id FROM campaigns WHERE id=? AND owner=?',(cid,uid)):abort(404)
                try:
                    anchor=date.fromisoformat(f['anchor'])
                    cycle=f['cycle']
                    interval=int(f.get('interval',7))
                    count=int(f['count'])
                    opts={k:int(f[k]) for k in ('duration','gap','period','grace','capacity')}
                    if not 1<=interval<=365 or not 0<=count<=60 or any(not 1<=v<=365 for k,v in opts.items() if k!='capacity') or not 1<=opts['capacity']<=2147483647:abort(400)
                    if cycle not in ('주','격주','월','직접') or anchor.isoformat()<s.today() or anchor.year>2099:abort(400)
                    end=date.fromisoformat(f['end']).isoformat() if f.get('end') else ''
                    if end and end<anchor.isoformat():abort(400)
                    opts.update(interval=interval,end=end,send='send' in f,notify='notify' in f)
                    day=anchor
                    for _ in range(min(count or 6,6)):
                        if end and day.isoformat()>end:break
                        preview.append(dates(day,opts))
                        day=advance(day,anchor,cycle,interval)
                except (ValueError,OverflowError):abort(400)
                if op=='save':
                    s.lock_user(c,uid)
                    if f.get('series'):
                        if not c.execute("""UPDATE v184_series SET anchor=?,next_day=?,cycle=?,remaining=?,settings=?,state='예약'
                            WHERE owner=? AND id=? AND cid=? AND state NOT IN ('취소','완료') RETURNING id""",
                            (anchor.isoformat(),anchor.isoformat(),cycle,count,json.dumps(opts),uid,f['series'],cid)).fetchone():abort(404)
                    else:
                        if s.one(c,"SELECT id FROM v184_series WHERE owner=? AND cid=? AND state NOT IN ('완료','취소')",(uid,cid)):abort(409)
                        c.execute("INSERT INTO v184_series VALUES(?,?,?,?,?,?,?,0,?,'예약')",
                                  (secrets.token_hex(12),uid,cid,anchor.isoformat(),anchor.isoformat(),cycle,count,json.dumps(opts)))
                    return redirect('/repeat')
                if op!='preview':abort(400)
            series=c.execute('SELECT * FROM v184_series WHERE owner=? ORDER BY next_day',(uid,)).fetchall()
            contacts=c.execute("""SELECT j.reviewer,u.name,COUNT(*) AS total,MAX(j.id) AS jid,MAX(t.flag) AS flag,
                AVG(r.stars) AS rating FROM v06_jobs j JOIN users u ON j.reviewer=u.id
                LEFT JOIN v184_contacts t ON t.owner=j.advertiser AND t.reviewer=j.reviewer
                LEFT JOIN v06_ratings r ON r.jid=j.id AND r.author=j.advertiser
                WHERE j.advertiser=? AND j.status='completed' GROUP BY j.reviewer,u.name""",(uid,)).fetchall()
            rounds=c.execute("""SELECT t.series,t.seq,t.cid,a.title,a.capacity,
                (SELECT SUM(views) FROM v152_views v WHERE v.cid=t.cid) AS views,
                (SELECT COUNT(*) FROM v05_applications b WHERE b.cid=t.cid AND b.status<>'cancelled') AS applications,
                (SELECT COUNT(*) FROM v05_applications b WHERE b.cid=t.cid AND b.status IN ('selected','submitted','completed')) AS selected,
                (SELECT COUNT(*) FROM v05_applications b WHERE b.cid=t.cid AND b.status='completed') AS done
                FROM v184_round t JOIN campaigns a ON a.id=t.cid WHERE a.owner=? ORDER BY a.id DESC""",(uid,)).fetchall()
            previous={}
            summary=[]
            for row in reversed(rounds):
                item=dict(row)
                old=previous.get(row['series'])
                item['delta']=row['applications']-old if old is not None else None
                previous[row['series']]=row['applications']
                summary.append(item)
            rounds=list(reversed(summary))
            campaigns=c.execute('SELECT id,title,capacity FROM campaigns WHERE owner=? ORDER BY id DESC',(uid,)).fetchall()
            form=request.form.to_dict()
            for r in series:
                if request.args.get('edit')==r['id']:
                    form=dict(json.loads(r['settings']),cid=r['cid'],anchor=max(s.today(),r['next_day']),series=r['id'],cycle=r['cycle'],count=r['remaining'])
        return show('repeat',u=u,series=series,contacts=contacts,rounds=rounds,campaigns=campaigns,preview=preview,form=form,today=s.today())

def channel(url):
    parsed=urlsplit(url)
    host=(parsed.hostname or '').removeprefix('www.').removeprefix('m.')
    if len(url)>300 or parsed.scheme!='https' or parsed.username or parsed.query or parsed.fragment or host not in (
        'blog.naver.com','instagram.com','youtube.com','tiktok.com','clip.naver.com','threads.com','threads.net'):raise ValueError()
    slug=parsed.path.strip('/').lower()
    if any(x.isspace() for x in url) or parsed.port or not slug or slug in (".","..") or "%" in slug or "\\" in slug or '/' in slug and not (host=='youtube.com' and slug.startswith('channel/')):raise ValueError()
    return host.replace('threads.net','threads.com')+'/'+slug

def badges(c,uid):
    return [r['kind']+' 확인' for r in c.execute("SELECT DISTINCT kind FROM v181_check WHERE uid=? AND state='승인'",(uid,)).fetchall()]

LABELS=dict(region='관심 지역과 방문 가능 인접 지역',topic='관심 분야',channel='활동 채널',kind='체험 유형',benefit='선호 혜택',fee='최소 원고료(숫자)',schedule='희망 일정(평일·주말 등)',exclude='제외 분야')

def preferences(c,u):
    r=s.one(c,'SELECT * FROM v182_pref WHERE uid=?',(u['id'],))
    if r:return json.loads(r['prefs']),r['reset_at']
    return dict(region=u['region'] or '',topic=u['category'] or '',channel=u['channel'] or ''),''

def weighted(checks):
    total=sum(w for k,ok,w in checks if ok is not None)
    return round(100*sum(w for k,ok,w in checks if ok)/total) if total>=30 else None

def recommend(c,u,full=False):
    if not u or u['role']!='reviewer':return {}
    p,reset=preferences(c,u)
    if p.get('off'):return {}
    import v131_store as ext
    since=max(reset,(datetime.now(policy.KST)-timedelta(days=30)).isoformat())
    recent={r['category'] for r in c.execute("""SELECT DISTINCT a.category FROM campaigns a JOIN v05_applications b ON a.id=b.cid
               WHERE b.reviewer=? AND b.created>=? AND b.status<>'cancelled'""",(u['id'],since)).fetchall()}
    recent.update(r['category'] for r in c.execute('SELECT DISTINCT a.category FROM v182_interest i JOIN campaigns a ON a.id=i.cid WHERE i.reviewer=? AND i.stamp>=?',(u['id'],since)).fetchall())
    rows=c.execute("""SELECT a.*,m.closes AS deadline,m.benefit,d.payload FROM campaigns a JOIN v05_campaigns m ON a.id=m.cid
        LEFT JOIN v170_details d ON d.cid=a.id WHERE m.status='open' AND m.opens<=? AND m.closes>=?
        ORDER BY a.id DESC LIMIT 100""",(s.today(),s.today())).fetchall()
    sql,args=ext.active_query(date.fromisoformat(s.today()))
    outside=c.execute(sql+' ORDER BY first_seen DESC LIMIT 100',args).fetchall()
    def match(key,value):
        words=[v.strip() for v in p.get(key,'').split(',') if v.strip()]
        return any(w in value for w in words) if words and value else None
    results=[]
    for row in [*rows,*outside]:
        r=dict(row)
        x=json.loads(r.get('payload') or '{}')
        text=' '.join(filter(None,[r['title'],r.get('category'),r.get('benefit')]))
        if match('exclude',text):continue
        kind=x.get('kind') or r.get('kind')
        area=None if kind=='배송형' else match('region',r['region'])
        fee=r.get('reward',r.get('fee'))
        minimum=r.get('minimum')
        channels=x.get('channels') or [r['channel']]
        benefit=match('benefit',r['benefit'])
        if p.get('fee') and fee is not None:benefit=fee>=int(p['fee']) and benefit is not False
        checks=[('지역',area,25),('분야',match('topic',text),20),
                ('채널',all(match('channel',v) for v in channels) if x.get('mode')=='모두' and p.get('channel') else match('channel',' '.join(filter(None,channels))),15),
                ('방문자',minimum<=(u['visitors'] or 0) if minimum is not None else None,15),
                ('유형',match('kind',kind),10),('혜택',benefit,5),('최근 관심·신청',r.get('category') in recent if recent and r.get('category') else None,10)]
        if r.get('url') and not ext.safe_url(r['url']):continue
        results.append(dict(title=r['title'],url=r.get('url') or '/campaign/'+str(r['id']),source=r.get('source') or '직접 모집',
            score=weighted(checks),why=[name for name,ok,w in checks if ok],area=area,starter=minimum==0,paid=bool(fee and fee>0),
            today=r['deadline']==s.today(),similar=checks[-1][1],schedule=match('schedule',x.get('venue')),
            low=bool(r.get('capacity') and r.get('applicants') is not None and r['applicants']<r['capacity'])))
    results.sort(key=lambda r:(r['score'] if r['score'] is not None else -1,bool(r['schedule'])),reverse=True)
    groups={}
    seen=set()
    for k,label in [('score','조건별 추천 공고'),('area','우리 동네'),('low','신청 인원이 모집 인원 미만'),('starter','방문자 제한 없음'),('paid','원고료 지급'),('today','오늘 마감'),('similar','최근 관심·신청과 유사')]:
        chosen=[r for r in results if r[k] and r['url'] not in seen][:5 if full else 3]
        if chosen:groups[label]=chosen
        seen.update(r['url'] for r in chosen)
        if not full:break
    return groups

def rank(c,rows,r):
    for x in rows:
        done=c.execute("""SELECT due,(SELECT MIN(created) FROM v06_submissions WHERE jid=j.id) AS sent FROM v06_jobs j
            WHERE reviewer=? AND status='completed'""",(x['id'],)).fetchall()
        timed=[d for d in done if d['due'] and d['sent']]
        checks=[('분야',r['category'] in x['topics'] if x['topics'] else None,25),
                ('채널',r['channel'] in x['channels'] if x['channels'] else None,20),
                ('지역',x['region'] in r['region'] if x['region'] and r['region'] else None,15),
                ('방문자',(x['visitors'] or 0)>=r['minimum'] if r['minimum'] else None,15),
                ('완료 이력',True if done else None,10),('기한 준수',all(d['sent'][:10]<=d['due'] for d in timed) if timed else None,10),
                ('SNS 확인','SNS 확인' in badges(c,x['id']),5)]
        x.update(checks=checks,score=weighted(checks))
    return sorted(rows,key=lambda x:x['score'] if x['score'] is not None else -1,reverse=True)

def advertiser_progress(c,u):
    uid=u['id']
    identity=hashlib.sha256(u['email'].strip().lower().encode()).hexdigest()
    verified=s.one(c,"SELECT id FROM v181_check WHERE uid=? AND kind='이메일' AND state='승인' AND identity=?",(uid,identity))
    campaign=s.one(c,"""SELECT a.id,a.title,m.description,m.benefit FROM campaigns a
        JOIN v05_campaigns m ON a.id=m.cid WHERE a.owner=? AND m.status='open'
        AND m.opens<=? AND m.closes>=? AND a.capacity>0 AND a.reward>=0
        AND TRIM(a.title)<>'' AND TRIM(a.category)<>'' AND TRIM(a.region)<>'' AND TRIM(a.channel)<>''
        AND (TRIM(m.benefit)<>'' OR a.reward>0) ORDER BY a.id LIMIT 1""",(uid,s.today(),s.today()))
    return dict(verified=bool(verified),identity=identity,campaign=campaign,
                invited=bool(s.one(c,'SELECT uid FROM v174_refs WHERE uid=? AND inviter<>?',(uid,uid))),
                event=bool(s.one(c,'SELECT uid FROM v160_grants WHERE uid=?',(uid,))))


def grant(c,u):
    uid=u['id']
    today=s.today()
    def issue(key,plan,days,review=False):
        review=review or plan=='PREMIUM' and s.count(c,"SELECT COUNT(*) AS n FROM v183_voucher WHERE uid=? AND plan='PREMIUM' AND earned=?",(uid,today))>=2
        c.execute("INSERT INTO v183_voucher VALUES(?,?,?,?,?,0,0,?) ON CONFLICT(id) DO NOTHING",(key,uid,plan,days,today,'검토' if review else '보관'))
    if s.one(c,"SELECT uid FROM v174_refs WHERE uid=?",(uid,)) and not s.one(c,'SELECT uid FROM v160_grants WHERE uid=?',(uid,)):
        if not s.one(c,"SELECT id FROM v183_voucher WHERE uid=? AND plan='PRO'",(uid,)):
            if u['role']=='advertiser':
                progress=advertiser_progress(c,u)
                row=progress['campaign']
                if progress['invited'] and progress['verified'] and row:
                    duplicate=s.one(c,"""SELECT a.id FROM campaigns a JOIN v05_campaigns m ON m.cid=a.id
                        WHERE a.owner<>? AND LOWER(TRIM(a.title))=LOWER(TRIM(?))
                        AND TRIM(m.description)=TRIM(?) AND TRIM(m.benefit)=TRIM(?) LIMIT 1""",
                        (uid,row['title'],row['description'],row['benefit']))
                    issue('ad-'+progress['identity'],'PRO',14,bool(duplicate))
            elif u['role']=='reviewer':
                check=s.one(c,"SELECT identity FROM v181_check WHERE uid=? AND kind='SNS' AND state='승인' ORDER BY created LIMIT 1",(uid,))
                if check:issue('new-'+hashlib.sha256(check['identity'].encode()).hexdigest(),'PRO',7)
    for length,limit in [(7,5),(4,15)]:
        if s.count(c,"SELECT COUNT(*) AS n FROM v183_voucher WHERE uid=? AND plan='PREMIUM' AND earned>=?",(uid,today[:length]))>=limit:return
    eligible=c.execute("""SELECT DISTINCT r.uid FROM v174_refs r JOIN v06_jobs j ON (r.uid=j.advertiser OR r.uid=j.reviewer)
        JOIN v05_applications a ON a.cid=j.cid AND a.reviewer=j.reviewer
        WHERE r.inviter=? AND j.advertiser<>? AND j.reviewer<>? AND j.reviewer<>j.advertiser
        AND j.status='completed' AND a.status='completed'
        AND EXISTS(SELECT 1 FROM v06_submissions b WHERE b.jid=j.id)
        ORDER BY r.uid""",(uid,uid,uid)).fetchall()
    for r in eligible:
        key='ref-'+str(r['uid'])
        if not s.one(c,'SELECT id FROM v183_voucher WHERE id=?',(key,)):
            issue(key,'PREMIUM',7)
            return

def advance(day,anchor,cycle,interval):
    if cycle!='월':return day+timedelta(days={'주':7,'격주':14}.get(cycle,interval))
    year=day.year+int(day.month==12)
    month=day.month%12+1
    return date(year,month,min(anchor.day,calendar.monthrange(year,month)[1]))

def dates(day,o):
    close=day+timedelta(days=o['duration']-1)
    announce=close+timedelta(days=o['gap'])
    finish=announce+timedelta(days=o['period'])
    return dict(opens=day.isoformat(),closes=close.isoformat(),announce=announce.isoformat(),
                experience=(announce+timedelta(days=1)).isoformat(),finish=finish.isoformat(),
                due=(finish+timedelta(days=o['grace'])).isoformat())

def publish(c,key):
    row=c.execute("""UPDATE v184_series SET id=id WHERE id=? AND state='예약' AND next_day<=? RETURNING *""",(key,s.today())).fetchone()
    if not row:return
    uid=row['owner']
    source=row['cid']
    o=json.loads(row['settings'])
    day=date.fromisoformat(row['next_day'])
    schedule=dates(day,o)
    def stop(state):c.execute("UPDATE v184_series SET state=? WHERE id=?",(state,key))
    if schedule['closes']<s.today():return stop('일정 재설정 필요')
    user=s.lock_member(c,uid)
    if not policy.paid(user['plan']):return stop('등급 확인')
    a=s.one(c,"SELECT * FROM campaigns WHERE id=? AND owner=?",(source,uid))
    m=s.one(c,"SELECT * FROM v05_campaigns WHERE cid=?",(source,))
    if not a or not m:return stop('원본 확인')
    values=[a[k] for k in ('title','category','channel','region','minimum','reward')]+[o['capacity']]
    meta=(schedule['opens'],schedule['closes'],m['benefit'],m['conditions'],m['description'])
    try:cid=s.add_campaign(c,uid,values,meta)
    except ValueError:return stop('한도 확인')
    d=campaign170.get(c,source)
    d.pop('revision',None)
    d.update(schedule)
    c.execute('INSERT INTO v170_details VALUES(?,?,?,?,1)',(cid,d.get('kind',''),'|'.join(d.get('channels',[a['channel']])),json.dumps(d)))
    campaign170.record(c,cid)
    c.execute('INSERT INTO v184_round VALUES(?,?,?)',(key,row['seq']+1,cid))
    nxt=advance(day,date.fromisoformat(row['anchor']),row['cycle'],o['interval']).isoformat()
    finished=row['remaining']==1 or (o['end'] and nxt>o['end'])
    c.execute("UPDATE v184_series SET seq=seq+1,remaining=?,next_day=?,state=? WHERE id=?",
              (max(0,row['remaining']-1),nxt,'완료' if finished else '예약',key))
    if o['send']:
        for t in c.execute("""SELECT reviewer FROM v184_contacts WHERE owner=? AND flag='즐겨찾기'
                AND NOT EXISTS(SELECT 1 FROM community_blocks b WHERE (b.uid=owner AND b.target=reviewer)
                 OR (b.uid=reviewer AND b.target=owner)) ORDER BY reviewer LIMIT 30""",(uid,)).fetchall():
            target=t['reviewer']
            pref=s.one(c,'SELECT prefs FROM v182_pref WHERE uid=?',(target,))
            if not pref or not json.loads(pref['prefs']).get('consent'):continue
            try:jobs.offer(c,uid,[target],a['title'],'정기 모집 재협업 제안',a['reward'],schedule['due'],m['conditions'],cid)
            except ValueError:continue
