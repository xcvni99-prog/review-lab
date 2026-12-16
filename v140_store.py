"""Reviewer community, additive portable SQLite/PostgreSQL storage."""
import secrets
from datetime import timedelta,datetime
from v05_store import stamp, today
from v130_store import safe_link
BOARDS={'free':'자유게시판','neighbors':'서이추 품앗이','social':'SNS 품앗이','info':'체험단 정보 공유','tips':'블로그·SNS 운영 팁','qa':'질문과 답변','success':'활동 인증·성과 공유','hello':'가입 인사'}
PLATFORMS=('네이버 블로그','인스타그램','네이버 클립','유튜브','틱톡','스레드','기타')
def migrate(c):
 for sql in [
 'CREATE TABLE IF NOT EXISTS community_notices(id TEXT PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL,enabled INTEGER NOT NULL,pinned INTEGER NOT NULL,created TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS community_boards(code TEXT PRIMARY KEY, enabled INTEGER NOT NULL, position INTEGER NOT NULL)',
 'CREATE TABLE IF NOT EXISTS community_posts(id TEXT PRIMARY KEY,uid BIGINT NOT NULL,board TEXT NOT NULL,title TEXT NOT NULL,body TEXT NOT NULL,tags TEXT NOT NULL,link TEXT NOT NULL,image TEXT NOT NULL,created TEXT NOT NULL,updated TEXT NOT NULL,state TEXT NOT NULL,views INTEGER NOT NULL DEFAULT 0,pinned INTEGER NOT NULL DEFAULT 0,accepted TEXT NOT NULL DEFAULT \'\',platform TEXT NOT NULL DEFAULT \'\',exchange_type TEXT NOT NULL DEFAULT \'\',capacity INTEGER NOT NULL DEFAULT 0,deadline TEXT NOT NULL DEFAULT \'\',approval INTEGER NOT NULL DEFAULT 0,closed INTEGER NOT NULL DEFAULT 0,field TEXT NOT NULL DEFAULT \'\')',
 'CREATE TABLE IF NOT EXISTS community_comments(id TEXT PRIMARY KEY,post TEXT NOT NULL,uid BIGINT NOT NULL,parent TEXT NOT NULL,body TEXT NOT NULL,created TEXT NOT NULL,state TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS community_reactions(post TEXT NOT NULL,uid BIGINT NOT NULL,kind TEXT NOT NULL,PRIMARY KEY(post,uid,kind))',
 'CREATE TABLE IF NOT EXISTS community_participants(post TEXT NOT NULL,uid BIGINT NOT NULL,link TEXT NOT NULL,state TEXT NOT NULL,owner_done INTEGER NOT NULL DEFAULT 0,member_done INTEGER NOT NULL DEFAULT 0,created TEXT NOT NULL,PRIMARY KEY(post,uid))',
 'CREATE TABLE IF NOT EXISTS community_blocks(uid BIGINT NOT NULL,target BIGINT NOT NULL,PRIMARY KEY(uid,target))',
 'CREATE TABLE IF NOT EXISTS community_reports(id TEXT PRIMARY KEY,uid BIGINT NOT NULL,kind TEXT NOT NULL,target TEXT NOT NULL,reason TEXT NOT NULL,state TEXT NOT NULL,created TEXT NOT NULL,UNIQUE(uid,kind,target))',
 'CREATE TABLE IF NOT EXISTS community_limits(uid BIGINT PRIMARY KEY,until_at TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS community_audit(id TEXT PRIMARY KEY,uid BIGINT NOT NULL,action TEXT NOT NULL,target TEXT NOT NULL,created TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS community_events(id TEXT PRIMARY KEY,uid BIGINT NOT NULL,title TEXT NOT NULL,post TEXT NOT NULL,created TEXT NOT NULL)',
 'CREATE TABLE IF NOT EXISTS community_badges(uid BIGINT NOT NULL,code TEXT NOT NULL,PRIMARY KEY(uid,code))',
 'CREATE INDEX IF NOT EXISTS community_posts_board ON community_posts(board,state,created)',
 'CREATE INDEX IF NOT EXISTS community_comments_post ON community_comments(post,state)',
 'CREATE INDEX IF NOT EXISTS community_events_uid ON community_events(uid,created)']:
  c.execute(sql)
 for i,k in enumerate(BOARDS):c.execute('INSERT INTO community_boards VALUES(?,1,?) ON CONFLICT(code) DO NOTHING',(k,i))
def ident():return secrets.token_hex(16)
def count(c,q,args=()):return c.execute(q,args).fetchone()['n']
def member(c,uid,write=False):
 u=c.execute('SELECT id,role,name FROM users WHERE id=?',(uid,)).fetchone()
 if not u or u['role']!='reviewer':raise ValueError('리뷰어 회원 전용입니다.')
 if write:
  r=c.execute('SELECT until_at FROM community_limits WHERE uid=?',(uid,)).fetchone()
  if r and (r['until_at']=='forever' or r['until_at']>stamp()):raise ValueError('커뮤니티 활동이 제한되어 있습니다.')
 return u
def lock(c,uid):
 c.execute('UPDATE users SET id=id WHERE id=?',(uid,));return member(c,uid,True)
def text(v,maxlen):
 v=(v or '').strip()
 if not 1<=len(v)<=maxlen:raise ValueError('입력 길이를 확인하세요.')
 return v
def url(v):
 v=safe_link(v or '')
 if v and (not v.startswith('https://') or len(v)>1000):raise ValueError('HTTPS 주소를 입력하세요.')
 return v
def post(c,pid,uid=None,admin=False):
 r=c.execute('SELECT p.*,u.name FROM community_posts p JOIN users u ON u.id=p.uid WHERE p.id=?',(pid,)).fetchone()
 if not r or (not admin and (r['state']!='public' or not c.execute('SELECT 1 FROM community_boards WHERE code=? AND enabled=1',(r['board'],)).fetchone() or (uid and blocked(c,uid,r['uid'])))):raise ValueError('게시글을 찾을 수 없습니다.')
 return dict(r)
def blocked(c,uid,target):return bool(c.execute('SELECT 1 FROM community_blocks WHERE uid=? AND target=?',(uid,target)).fetchone())
def event(c,uid,title,pid):c.execute('INSERT INTO community_events VALUES(?,?,?,?,?)',(ident(),uid,title,pid,stamp()))
def save(c,uid,data,pid=None,draft=False):
 lock(c,uid); board=data.get('board','free'); title=text(data.get('title'),100); body=text(data.get('body'),10000)
 if board not in BOARDS or not c.execute('SELECT 1 FROM community_boards WHERE code=? AND enabled=1',(board,)).fetchone():raise ValueError('게시판을 선택하세요.')
 old=None
 if pid:
  old=post(c,pid,admin=True)
  if old['uid']!=uid or old['state'] not in ('public','draft'):raise ValueError('수정 권한이 없습니다.')
 elif count(c,'SELECT COUNT(*) AS n FROM community_posts WHERE uid=? AND created>?',(uid,(datetime.fromisoformat(stamp())-timedelta(minutes=1)).isoformat()))>=5:raise ValueError('잠시 후 다시 작성하세요.')
 link=url(data.get('link')); image=url(data.get('image')); tags=(data.get('tags') or '')[:200]; field=(data.get('field') or '')[:100]; platform=''; typ=''; cap=0; deadline=''; approval=0
 if board in ('neighbors','social'):
  platform=data.get('platform','');typ=text(data.get('exchange_type') or '자발적 소통',80);cap=int(data.get('capacity') or 0);deadline=data.get('deadline') or '';approval=int(data.get('approval')=='1')
  if platform not in PLATFORMS or cap not in (0,5,10,20,30,50) or not link or not today()<=deadline<=(datetime.fromisoformat(today())+timedelta(days=90)).date().isoformat():raise ValueError('품앗이 모집 조건을 확인하세요.')
  datetime.fromisoformat(deadline)
  if old and count(c,'SELECT COUNT(*) AS n FROM community_participants WHERE post=?',(pid,)) and any(old[k]!=v for k,v in [('board',board),('capacity',cap),('platform',platform),('deadline',deadline),('approval',approval)]):raise ValueError('참여자가 있는 모집 조건은 변경할 수 없습니다.')
 if old and old['board']!=board and count(c,'SELECT COUNT(*) AS n FROM community_participants WHERE post=?',(pid,)):raise ValueError('참여자가 있는 게시판은 변경할 수 없습니다.')
 state='draft' if draft else 'public'
 if old:
  if old['state']=='public' and draft:raise ValueError('공개 글은 임시저장으로 변경할 수 없습니다.')
  c.execute('UPDATE community_posts SET board=?,title=?,body=?,tags=?,link=?,image=?,updated=?,state=?,platform=?,exchange_type=?,capacity=?,deadline=?,approval=?,field=? WHERE id=?',(board,title,body,tags,link,image,stamp(),state,platform,typ,cap,deadline,approval,field,pid))
 else:
  pid=ident();c.execute('INSERT INTO community_posts(id,uid,board,title,body,tags,link,image,created,updated,state,platform,exchange_type,capacity,deadline,approval,field) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(pid,uid,board,title,body,tags,link,image,stamp(),stamp(),state,platform,typ,cap,deadline,approval,field))
 return pid
def rows(c,uid,board='',q='',sort='new',mode='',page=1,period=''):
 where=['p.state=\'public\'','NOT EXISTS(SELECT 1 FROM community_blocks b WHERE b.uid=? AND b.target=p.uid)','EXISTS(SELECT 1 FROM community_boards b WHERE b.code=p.board AND b.enabled=1)'];args=[uid]
 if mode=='draft':where=["p.state='draft'",'p.uid=?'];args=[uid]
 elif mode=='mine':where.append('p.uid=?');args.append(uid)
 elif mode=='saved':where.append("EXISTS(SELECT 1 FROM community_reactions r WHERE r.post=p.id AND r.uid=? AND r.kind='save')");args.append(uid)
 elif mode=='joined':where.append('EXISTS(SELECT 1 FROM community_participants j WHERE j.post=p.id AND j.uid=?)');args.append(uid)
 if board in BOARDS:where.append('p.board=?');args.append(board)
 if q:where.append('(p.title LIKE ? OR p.body LIKE ? OR p.tags LIKE ? OR u.name LIKE ?)');args += ['%'+q[:100]+'%']*4
 if period in ('day','week','month'):where.append('p.created>=?');args.append((datetime.fromisoformat(stamp())-timedelta(days={'day':1,'week':7,'month':30}[period])).isoformat())
 order={'new':'p.created DESC','popular':'likes DESC,comments DESC,p.views DESC','views':'p.views DESC','comments':'comments DESC'}.get(sort,'p.created DESC')
 return c.execute('SELECT p.*,u.name,(SELECT COUNT(*) FROM community_reactions r WHERE r.post=p.id AND r.kind=\'like\') AS likes,(SELECT COUNT(*) FROM community_comments m WHERE m.post=p.id AND m.state=\'public\') AS comments FROM community_posts p JOIN users u ON u.id=p.uid WHERE '+' AND '.join(where)+' ORDER BY p.pinned DESC,'+order+',p.id DESC LIMIT 21 OFFSET ?',args+[max(0,min(page,10000)-1)*20]).fetchall()
def comment(c,uid,pid,body,parent=''):
 lock(c,uid);p=post(c,pid,uid);body=text(body,2000)
 if parent and not c.execute("SELECT 1 FROM community_comments WHERE id=? AND post=? AND state='public' AND parent=''",(parent,pid)).fetchone():raise ValueError('답글 대상이 없습니다.')
 if count(c,'SELECT COUNT(*) AS n FROM community_comments WHERE uid=? AND created>?',(uid,(datetime.fromisoformat(stamp())-timedelta(minutes=1)).isoformat()))>=10:raise ValueError('잠시 후 다시 작성하세요.')
 cid=ident();c.execute('INSERT INTO community_comments VALUES(?,?,?,?,?,?,?)',(cid,pid,uid,parent,body,stamp(),'public'))
 recipients={p['uid']}
 if parent:recipients.add(c.execute('SELECT uid FROM community_comments WHERE id=?',(parent,)).fetchone()['uid'])
 for target in recipients-{uid}:event(c,target,'새로운 댓글이 등록되었습니다.',pid)
 return cid
def react(c,uid,pid,kind):
 lock(c,uid);post(c,pid,uid)
 if kind not in ('like','save'):raise ValueError('잘못된 반응입니다.')
 r=c.execute('DELETE FROM community_reactions WHERE post=? AND uid=? AND kind=?',(pid,uid,kind))
 if not r.rowcount:c.execute('INSERT INTO community_reactions VALUES(?,?,?)',(pid,uid,kind))
def exchange(c,uid,pid,action,link='',target=None):
 lock(c,uid);c.execute('UPDATE community_posts SET id=id WHERE id=?',(pid,));p=post(c,pid,uid)
 if p['board'] not in ('neighbors','social'):raise ValueError('품앗이 글이 아닙니다.')
 owner=p['uid']==uid; target=int(target or uid)
 if action=='join':
  if owner or p['closed'] or p['deadline']<today():raise ValueError('참여할 수 없는 모집입니다.')
  link=url(link)
  if not link:raise ValueError('SNS 주소를 입력하세요.')
  if p['capacity'] and count(c,"SELECT COUNT(*) AS n FROM community_participants WHERE post=? AND state IN ('pending','joined','done')",(pid,))>=p['capacity']:raise ValueError('모집 정원이 찼습니다.')
  if c.execute('SELECT 1 FROM community_participants WHERE post=? AND uid=?',(pid,uid)).fetchone():raise ValueError('이미 참여했습니다.')
  c.execute('INSERT INTO community_participants VALUES(?,?,?,?,0,0,?)',(pid,uid,link,'pending' if p['approval'] else 'joined',stamp()));event(c,p['uid'],'새로운 품앗이 참여 신청',pid);return
 if action=='close' and owner:c.execute('UPDATE community_posts SET closed=1 WHERE id=?',(pid,));return
 if not owner and target!=uid:raise ValueError('권한이 없습니다.')
 r=c.execute('SELECT * FROM community_participants WHERE post=? AND uid=?',(pid,target)).fetchone()
 if not r:raise ValueError('참여 기록이 없습니다.')
 if action in ('approve','reject') and owner and r['state']=='pending':
  c.execute('UPDATE community_participants SET state=? WHERE post=? AND uid=?',('joined' if action=='approve' else 'rejected',pid,target));event(c,target,'품앗이 참여 '+('승인' if action=='approve' else '반려'),pid)
 elif action=='done' and r['state']=='joined':
  col='owner_done' if owner else 'member_done'
  if r[col]:return
  c.execute('UPDATE community_participants SET '+col+'=1 WHERE post=? AND uid=?',(pid,target));c.execute("UPDATE community_participants SET state='done' WHERE post=? AND uid=? AND owner_done=1 AND member_done=1",(pid,target));event(c,target if owner else p['uid'],'상대방이 교류 완료를 확인했습니다.',pid)
 elif action=='cancel' and not owner and r['state'] in ('pending','joined'):c.execute("UPDATE community_participants SET state='cancelled' WHERE post=? AND uid=?",(pid,target))
 else:raise ValueError('처리할 수 없는 상태입니다.')
def notifications(c,uid):
 u=c.execute('SELECT role FROM users WHERE id=?',(uid,)).fetchone()
 if not u or u['role']!='reviewer':return []
 out=[dict(key='community:'+r['id'],title=r['title'],link='/community/post/'+r['post'],kind='커뮤니티') for r in c.execute("SELECT e.* FROM community_events e JOIN community_posts p ON p.id=e.post WHERE e.uid=? AND p.state='public' AND EXISTS(SELECT 1 FROM community_boards b WHERE b.code=p.board AND b.enabled=1) AND NOT EXISTS(SELECT 1 FROM community_blocks b WHERE b.uid=e.uid AND b.target=p.uid) ORDER BY e.created DESC LIMIT 100",(uid,)).fetchall()]
 for p in c.execute("SELECT DISTINCT p.id,p.title,p.deadline,p.closed FROM community_posts p LEFT JOIN community_participants j ON j.post=p.id WHERE p.state='public' AND p.board IN ('neighbors','social') AND (p.uid=? OR (j.uid=? AND j.state IN ('pending','joined'))) AND p.deadline<=? AND EXISTS(SELECT 1 FROM community_boards b WHERE b.code=p.board AND b.enabled=1) AND NOT EXISTS(SELECT 1 FROM community_blocks b WHERE b.uid=? AND b.target=p.uid)",(uid,uid,(datetime.fromisoformat(today())+timedelta(days=3)).date().isoformat(),uid)).fetchall():
  ended=p['closed'] or p['deadline']<today();out.append(dict(key='community:deadline:'+p['id']+':'+p['deadline']+':'+str(bool(ended)),title=p['title']+(' · 모집 종료' if ended else ' · 모집 마감 임박'),link='/community/post/'+p['id'],kind='커뮤니티'))
 for r in c.execute('SELECT code FROM community_badges WHERE uid=?',(uid,)).fetchall():out.append(dict(key='community:badge:'+r['code'],title='새로운 활동 배지 · '+r['code'],link='/community/activity',kind='커뮤니티'))
 for r in c.execute('SELECT id,title FROM community_notices WHERE enabled=1 ORDER BY pinned DESC,created DESC LIMIT 30').fetchall():out.append(dict(key='community:notice:'+r['id'],title=r['title'],link='/community',kind='커뮤니티 공지'))
 return out
def badges(c,uid):
 checks=[('첫걸음',"SELECT COUNT(*) AS n FROM community_posts WHERE uid=? AND state='public'",(uid,),1),('첫 소통',"SELECT COUNT(*) AS n FROM community_comments WHERE uid=? AND state='public'",(uid,),1),('함께 성장',"SELECT COUNT(*) AS n FROM community_participants j JOIN community_posts p ON p.id=j.post WHERE j.state='done' AND (j.uid=? OR p.uid=?)",(uid,uid),1),('소통왕',"SELECT COUNT(*) AS n FROM community_comments WHERE uid=? AND state='public'",(uid,),50),('정보 나눔',"SELECT COUNT(*) AS n FROM community_posts WHERE uid=? AND state='public' AND board IN ('info','tips')",(uid,),10),('인기 리뷰어',"SELECT COUNT(*) AS n FROM community_reactions r JOIN community_posts p ON p.id=r.post WHERE p.uid=? AND p.state='public' AND r.kind='like' AND r.uid<>p.uid",(uid,),100),('품앗이 메이트',"SELECT COUNT(*) AS n FROM community_participants j JOIN community_posts p ON p.id=j.post WHERE j.state='done' AND (j.uid=? OR p.uid=?)",(uid,uid),30),('꾸준한 리뷰어',"SELECT COUNT(DISTINCT day) AS n FROM (SELECT SUBSTR(created,1,10) AS day FROM community_posts WHERE uid=? AND state='public' UNION SELECT SUBSTR(created,1,10) AS day FROM community_comments WHERE uid=? AND state='public') x",(uid,uid),30)]
 for name,q,args,n in checks:
  if count(c,q,args)>=n:c.execute('INSERT INTO community_badges VALUES(?,?) ON CONFLICT(uid,code) DO NOTHING',(uid,name))
 return [r['code'] for r in c.execute('SELECT code FROM community_badges WHERE uid=? ORDER BY code',(uid,)).fetchall()]
def moderate(c,uid,a,t,data):
 if a in ('post_hide','post_restore','post_delete','comment_hide','comment_restore','comment_delete'):
  kind,act=a.split('_');table={'post':'community_posts','comment':'community_comments'}[kind];state={'hide':'hidden','restore':'public','delete':'deleted'}[act];c.execute('UPDATE '+table+' SET state=? WHERE id=? AND state<>\'draft\'',(state,t))
 elif a=='pin':c.execute('UPDATE community_posts SET pinned=1-pinned WHERE id=?',(t,))
 elif a=='close':c.execute('UPDATE community_posts SET closed=1 WHERE id=?',(t,))
 elif a=='report_done':c.execute("UPDATE community_reports SET state='done' WHERE id=?",(t,))
 elif a=='limit':
  member(c,int(t));d=int(data.get('days',0))
  if d not in (0,1,3,7,30):raise ValueError('기간 오류')
  c.execute('INSERT INTO community_limits VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET until_at=excluded.until_at',(int(t),(datetime.fromisoformat(stamp())+timedelta(days=d)).isoformat() if d else 'forever'))
 elif a=='unlimit':c.execute('DELETE FROM community_limits WHERE uid=?',(int(t),))
 elif a=='notice_save':
  title=text(data.get('title'),100);body=text(data.get('body'),2000);enabled=int(data.get('enabled')=='1');pinned=int(data.get('pinned')=='1')
  if t:c.execute('UPDATE community_notices SET title=?,body=?,enabled=?,pinned=? WHERE id=?',(title,body,enabled,pinned,t))
  else:t=ident();c.execute('INSERT INTO community_notices VALUES(?,?,?,?,?,?)',(t,title,body,enabled,pinned,stamp()))
 elif a=='notice_delete':c.execute('DELETE FROM community_notices WHERE id=?',(t,))
 elif a=='board' and t in BOARDS:c.execute('UPDATE community_boards SET enabled=?,position=? WHERE code=?',(int(data.get('enabled')=='1'),int(data.get('position',0)),t))
 else:raise ValueError('관리 작업 오류')
 c.execute('INSERT INTO community_audit VALUES(?,?,?,?,?)',(ident(),uid,a,t,stamp()))
