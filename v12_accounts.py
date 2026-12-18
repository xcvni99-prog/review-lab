"""Private account metadata and single-use password reset tokens."""
import os, re, secrets, hashlib, time, smtplib, ssl
from email.message import EmailMessage
from v05_policy import CATEGORIES
from v05_store import lock_user

def migrate(c):
    c.execute("CREATE TABLE IF NOT EXISTS v12_account(uid BIGINT PRIMARY KEY,phone TEXT NOT NULL DEFAULT '',business TEXT NOT NULL DEFAULT '',industry TEXT NOT NULL DEFAULT '')")
    c.execute("CREATE TABLE IF NOT EXISTS v12_reset(uid BIGINT PRIMARY KEY,digest TEXT NOT NULL UNIQUE,expires BIGINT NOT NULL,issued BIGINT NOT NULL)")
    c.execute("CREATE TABLE IF NOT EXISTS v12_session_version(uid BIGINT PRIMARY KEY,version BIGINT NOT NULL DEFAULT 0)")

def metadata(c,uid):
    r=c.execute('SELECT * FROM v12_account WHERE uid=?',(uid,)).fetchone()
    return dict(r) if r else dict(phone='',business='',industry='')

def validate(role,name,phone,business='',industry=''):
    name=name.strip();phone=phone.strip().replace('-','').replace(' ','');business=business.strip()
    if not 1<=len(name)<=60:raise ValueError('닉네임은 1~60자로 입력하세요.')
    if phone and not re.fullmatch(r'01[016789][0-9]{7,8}',phone):raise ValueError('휴대폰 번호를 확인하세요.')
    if role=='advertiser':
        if not 1<=len(business)<=100 or industry not in CATEGORIES:raise ValueError('업체명과 업종 분야를 입력하세요.')
    else:business=industry=''
    return name,phone,business,industry

def save(c,uid,role,name,phone,business='',industry=''):
    name,phone,business,industry=validate(role,name,phone,business,industry)
    lock_user(c,uid)
    c.execute('UPDATE users SET name=? WHERE id=?',(name,uid))
    c.execute('INSERT INTO v12_account(uid,phone,business,industry) VALUES(?,?,?,?) ON CONFLICT(uid) DO UPDATE SET phone=excluded.phone,business=excluded.business,industry=excluded.industry',(uid,phone,business,industry))
    if role=='advertiser':c.execute('UPDATE users SET category=? WHERE id=?',(industry,uid))

def ad_category(c,u,requested):
    if u['role']=='advertiser':
        category=metadata(c,u['id'])['industry']
        if category not in CATEGORIES:raise ValueError('회원정보에서 업체명과 업종 분야를 먼저 등록하세요.')
        return category
    if requested not in CATEGORIES:raise ValueError('광고 분야를 확인하세요.')
    return requested

def digest(token):return hashlib.sha256(token.encode()).hexdigest()
def issue(c,uid,now=None):
    now=int(time.time() if now is None else now);lock_user(c,uid)
    old=c.execute('SELECT issued FROM v12_reset WHERE uid=?',(uid,)).fetchone()
    if old and now-old['issued']<60:return None
    token=secrets.token_urlsafe(32)
    c.execute('INSERT INTO v12_reset(uid,digest,expires,issued) VALUES(?,?,?,?) ON CONFLICT(uid) DO UPDATE SET digest=excluded.digest,expires=excluded.expires,issued=excluded.issued',(uid,digest(token),now+1800,now))
    return token

def version(c,uid):
    r=c.execute('SELECT version FROM v12_session_version WHERE uid=?',(uid,)).fetchone()
    return r['version'] if r else 0

def consume(c,token,password_hash,now=None):
    now=int(time.time() if now is None else now)
    if not 20<=len(token)<=100:return False
    r=c.execute('SELECT uid FROM v12_reset WHERE digest=? AND expires>?',(digest(token),now)).fetchone()
    if not r:return False
    uid=r['uid'];lock_user(c,uid)
    n=c.execute('DELETE FROM v12_reset WHERE uid=? AND digest=? AND expires>?',(uid,digest(token),now)).rowcount
    if n!=1:return False
    c.execute('UPDATE users SET password=? WHERE id=?',(password_hash,uid))
    c.execute('INSERT INTO v12_session_version(uid,version) VALUES(?,1) ON CONFLICT(uid) DO UPDATE SET version=v12_session_version.version+1',(uid,))
    return True

def send_reset(email,token,verify=False):
    host=os.getenv('SMTP_HOST','smtp.gmail.com');sender=os.getenv('SMTP_USER','');password=os.getenv('SMTP_PASSWORD','')
    if not sender or not password:raise RuntimeError('SMTP credentials unavailable')
    url='https://review-lab.onrender.com/reset-password?token='+token
    msg=EmailMessage();msg['Subject']='체험단 설계소 비밀번호 재설정';msg['From']=sender;msg['To']=email
    msg.set_content('30분 안에 다음 링크에서 새 비밀번호를 설정하세요. 요청하지 않았다면 무시하세요.\n'+url)
    if verify:
        msg.replace_header('Subject','체험단 설계소 이메일 확인')
        msg.set_content('로그인 후 30분 안에 https://review-lab.onrender.com/verify/email 에서 입력할 코드 · '+token)
    with smtplib.SMTP_SSL(host,int(os.getenv('SMTP_PORT','465')),timeout=10,context=ssl.create_default_context()) as smtp:
        smtp.login(sender,password);smtp.send_message(msg)
