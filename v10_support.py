"""Private service inquiries, additive schema and owner-scoped reads."""
import secrets
import v05_store as s

TOPICS = ('결제·환불', '계정·개인정보', '서비스 오류', '기타')

def migrate(c):
    c.execute("CREATE TABLE IF NOT EXISTS v10_support(id TEXT PRIMARY KEY, uid BIGINT NOT NULL, topic TEXT NOT NULL, message TEXT NOT NULL, status TEXT NOT NULL, created TEXT NOT NULL, answer TEXT NOT NULL DEFAULT '', answered TEXT NOT NULL DEFAULT '', actor BIGINT)")
    c.execute('CREATE INDEX IF NOT EXISTS v10_support_owner ON v10_support(uid,created)')

def create(c,uid,topic,message):
    message=message.strip()
    if topic not in TOPICS or not 1<=len(message)<=2000:raise ValueError('문의 유형과 내용을 확인하세요.')
    s.lock_user(c,uid)
    if s.one(c,"SELECT id FROM v10_support WHERE uid=? AND topic=? AND message=? AND status='open'",(uid,topic,message)):raise ValueError('같은 문의가 이미 접수되었습니다.')
    if s.count(c,"SELECT COUNT(*) AS n FROM v10_support WHERE uid=? AND status='open'",(uid,))>=10:raise ValueError('처리 대기 문의가 10건입니다.')
    ident=secrets.token_hex(16)
    c.execute("INSERT INTO v10_support(id,uid,topic,message,status,created) VALUES(?,?,?,?,'open',?)",(ident,uid,topic,message,s.stamp()))
    return ident

def own(c,uid):
    return c.execute('SELECT id,topic,message,status,created,answer,answered FROM v10_support WHERE uid=? ORDER BY created DESC,id DESC',(uid,)).fetchall()

def answer(c,actor,ident,message):
    message=message.strip()
    if not 1<=len(message)<=2000:raise ValueError('답변 내용을 확인하세요.')
    result=c.execute("UPDATE v10_support SET status='closed',answer=?,answered=?,actor=? WHERE id=? AND status='open'",(message,s.stamp(),actor,ident))
    if result.rowcount!=1:raise ValueError('이미 처리되었거나 존재하지 않는 문의입니다.')
