"""Additive editorial content and owner-scoped notification read state."""
import secrets
from datetime import date,timedelta
from urllib.parse import urlsplit
import v05_store as s

TONES=('lavender','pink','blue','mint')
def migrate(c):
    c.execute("CREATE TABLE IF NOT EXISTS v130_content(id TEXT PRIMARY KEY,kind TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,link TEXT NOT NULL,tone TEXT NOT NULL,enabled INTEGER NOT NULL,pinned INTEGER NOT NULL,updated TEXT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS v130_creative(uid BIGINT PRIMARY KEY,image TEXT NOT NULL,description TEXT NOT NULL)")
    c.execute('CREATE TABLE IF NOT EXISTS v130_reads(uid BIGINT NOT NULL,notice_key TEXT NOT NULL,PRIMARY KEY(uid,notice_key))')
    from v140_store import migrate as community_migrate
    community_migrate(c)

def safe_link(value):
    value=value.strip()
    if not value:return ''
    if any(ord(x)<33 or x=='\\' for x in value):raise ValueError('링크 형식을 확인하세요.')
    p=urlsplit(value)
    if (value.startswith('/') and not value.startswith('//') and not p.netloc and not p.scheme) or (p.scheme=='https' and p.hostname and not p.username and not p.password):return value
    raise ValueError('내부 경로 또는 HTTPS 링크만 입력하세요.')

def save(c,kind,title,body,link='',tone='lavender',enabled=True,pinned=False,ident=None):
    title=title.strip();body=body.strip();link=safe_link(link)
    if kind not in ('notice','banner') or tone not in TONES or not 1<=len(title)<=100 or not 1<=len(body)<=2000 or len(link)>1000:raise ValueError('제목, 내용 및 디자인을 확인하세요.')
    if ident:
        result=c.execute('UPDATE v130_content SET title=?,body=?,link=?,tone=?,enabled=?,pinned=?,updated=? WHERE id=? AND kind=?',(title,body,link,tone,int(enabled),int(pinned),s.stamp(),ident,kind))
        if result.rowcount!=1:raise ValueError('존재하지 않는 콘텐츠입니다.')
    else:
        ident=secrets.token_hex(16)
        c.execute('INSERT INTO v130_content VALUES(?,?,?,?,?,?,?,?,?)',(ident,kind,title,body,link,tone,int(enabled),int(pinned),s.stamp()))
    return ident

def remove(c,ident,kind):
    if kind not in ('notice','banner'):raise ValueError('콘텐츠 유형 오류')
    c.execute('DELETE FROM v130_content WHERE id=? AND kind=?',(ident,kind))

def content(c,kind,admin=False):
    return c.execute('SELECT * FROM v130_content WHERE kind=?'+('' if admin else ' AND enabled=1')+' ORDER BY pinned DESC,updated DESC,id DESC',(kind,)).fetchall()

def notifications(c,uid,external=False):
    result=[]
    def add(key,title,link,kind):result.append(dict(key=key,title=title,link=link,kind=kind))
    import workspace17,json
    for row in c.execute("SELECT * FROM v184_series WHERE owner=? AND state='예약' AND next_day>=? AND next_day<=?",(uid,s.today(),(date.fromisoformat(s.today())+timedelta(days=3)).isoformat())).fetchall():
        if json.loads(row['settings']).get('notify'):
            add('repeat:'+row['id']+row['next_day'],'정기 모집 예정 · '+row['next_day'],'/repeat','일정')
    for item in c.execute("SELECT j.id,j.title,t.due FROM v173_request t JOIN v06_jobs j ON t.jid=j.id WHERE t.sender<>? AND (j.reviewer=? OR j.advertiser=?) AND t.status='대기' AND t.prior=j.due AND j.status IN ('working','revision')",(uid,uid,uid)).fetchall():
        add(f"schedule:{item['id']}:{item['due']}",'일정 협의 요청 · '+item['title'],'/schedule/'+str(item['id']),'일정')
    pref,offers=workspace17.matches(c,dict(id=uid,region='',category=''))
    for offer in offers:
        if pref and offer['id']>pref['baseline']:
            add('match:'+str(offer['id']),'맞춤 모집 · '+offer['title'],'/campaign/'+str(offer['id']),'체험단')
    for r in c.execute('SELECT id,title FROM v130_content WHERE kind=? AND enabled=1 ORDER BY pinned DESC,updated DESC LIMIT 50',('notice',)).fetchall():add('notice:'+r['id'],r['title'],'/notices','공지사항')
    for r in c.execute('SELECT id,status FROM proposals WHERE receiver=? OR sender=? ORDER BY id DESC LIMIT 100',(uid,uid)).fetchall():add(f"offer:{r['id']}:{r['status']}",'협업 제안 · '+r['status'],'/collaboration/offers','협업')
    for r in c.execute('SELECT id,title,status,due FROM v06_jobs WHERE advertiser=? OR reviewer=? ORDER BY id DESC LIMIT 100',(uid,uid)).fetchall():
        states={'working':'진행 중','submitted':'검토 대기','revision':'수정 요청','completed':'완료','cancelled':'취소'}
        add(f"job:{r['id']}:{r['status']}",r['title']+' · '+states.get(r['status'],r['status']),'/collaboration/jobs','협업')
        if r['status'] not in ('completed','cancelled') and r['due'] and s.today()<=r['due']<=(date.fromisoformat(s.today())+timedelta(days=3)).isoformat():add(f"due:{r['id']}:{r['due']}",r['title']+' 제출 기한 임박','/collaboration/calendar','일정')
    for r in c.execute('SELECT a.cid,a.reviewer,a.status,c.title FROM v05_applications a JOIN campaigns c ON c.id=a.cid WHERE a.reviewer=? OR c.owner=? ORDER BY a.created DESC LIMIT 100',(uid,uid)).fetchall():
        add(f"application:{r['cid']}:{r['reviewer']}:{r['status']}",r['title']+' · '+{'applied':'신청','selected':'선정','rejected':'미선정','submitted':'제출','completed':'완료','cancelled':'취소'}.get(r['status'],r['status']),'/dashboard','체험단')
    for r in c.execute('SELECT plan,expires FROM v07_subscriptions WHERE uid=?',(uid,)).fetchall():
        if s.today()<=r['expires']<=(date.fromisoformat(s.today())+timedelta(days=7)).isoformat():add('subscription:'+r['expires'],r['plan']+' 이용 기간 종료 기준일 '+r['expires'],'/billing','구독')
    for r in c.execute('SELECT id,status FROM v05_ads WHERE uid=? ORDER BY id DESC LIMIT 50',(uid,)).fetchall():add(f"ad:{r['id']}:{r['status']}",'홍보 광고 · '+{'pending':'신청 대기','active':'집행 승인','stopped':'중단','rejected':'반려'}.get(r['status'],r['status']),'/ads','광고')
    for r in c.execute('SELECT id,status FROM v07_orders WHERE uid=? ORDER BY created DESC LIMIT 50',(uid,)).fetchall():add(f"order:{r['id']}:{r['status']}",'구독 주문 · '+{'pending':'결제 대기','paid':'결제 완료','cancelled':'취소'}.get(r['status'],r['status']),'/billing','결제')
    for r in c.execute("SELECT id FROM v10_support WHERE uid=? AND status='closed' ORDER BY answered DESC LIMIT 50",(uid,)).fetchall():add('support:'+r['id'],'1:1 문의에 답변이 등록되었습니다.','/support','문의')
    if external:
        from v131_store import deadlines
        result.extend(deadlines(c,uid))
        from v140_store import notifications as community_notifications
        result.extend(community_notifications(c,uid))
    seen={r['notice_key'] for r in c.execute('SELECT notice_key FROM v130_reads WHERE uid=?',(uid,)).fetchall()}
    for r in result:r['read']=r['key'] in seen
    return sorted(result,key=lambda r:r['read'])

def mark(c,uid,key,external=False):
    keys=[r['key'] for r in notifications(c,uid,external=external) if not r['read'] and (key=='all' or r['key']==key)]
    for k in keys:c.execute('INSERT INTO v130_reads VALUES(?,?) ON CONFLICT(uid,notice_key) DO NOTHING',(uid,k))
    return len(keys)

def save_creative(c,uid,image,description):
    u=s.lock_user(c,uid)
    if u['role'] not in ('reviewer','advertiser'):raise ValueError('회원 유형 오류')
    image=safe_link(image);description=description.strip()
    if (image and not image.startswith('https://')) or len(image)>1000 or len(description)>180:raise ValueError('HTTPS 이미지 주소와 180자 이내 소개를 입력하세요.')
    c.execute('INSERT INTO v130_creative VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET image=excluded.image,description=excluded.description',(uid,image,description))

def enrich_ads(c,rows):
    result=[]
    for row in rows:
        r=dict(row);p=c.execute('SELECT bio,business FROM v05_profiles WHERE uid=?',(r['uid'],)).fetchone()
        r['bio']=(p['bio'] or '')[:180] if p else '';r['business']=(p['business'] or '') if p else ''
        img=c.execute("SELECT image FROM v05_portfolio WHERE uid=? AND image<>'' ORDER BY id DESC LIMIT 1",(r['uid'],)).fetchone()
        r['image']=''
        if img:
            try:
                value=safe_link(img['image']);r['image']=value if value.startswith('https://') else ''
            except ValueError:pass
        creative=c.execute('SELECT image,description FROM v130_creative WHERE uid=?',(r['uid'],)).fetchone()
        if creative:
            if creative['image']:r['image']=creative['image']
            if creative['description']:r['bio']=creative['description']
        result.append(r)
    return result
