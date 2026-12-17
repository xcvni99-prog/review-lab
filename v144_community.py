"""Read-only community views. All dates use the stored KST calendar day."""
from datetime import date, timedelta
from urllib.parse import urlencode
from v05_store import today
from v140_store import BOARDS

TYPES = {'all':'전체', 'post':'작성글', 'comment':'댓글', 'join':'품앗이 참여',
         'draft':'임시저장', 'save':'스크랩', 'badge':'배지'}
STATES = {'joined':'참여 중', 'done':'완료', 'pending':'승인 대기',
          'rejected':'반려', 'cancelled':'취소'}

def paginate(c, sql, params, args, key, path, size=20):
    try:
        number = max(1, min(100000, int(args.get(key, 1))))
    except (ValueError, TypeError):
        number = 1
    rows = c.execute(sql+' LIMIT ? OFFSET ?', (*params, size+1, (number-1)*size)).fetchall()
    def link(n):
        return path+'?'+urlencode({**args,key:n})+'#'+key
    return dict(rows=rows[:size], number=number, prev=link(number-1) if number>1 else '',
                next=link(number+1) if len(rows)>size else '')

def activity(c, uid, args):
    kind = args.get('kind','all')
    if kind not in TYPES:
        kind='all'
    period = args.get('period','')
    if period not in ('7','30','90') or kind in ('save','badge'):
        period=''
    since = (date.fromisoformat(today())-timedelta(days=int(period)-1)).isoformat() if period else ''
    queries = {
        'post':"SELECT 'post' AS kind,p.id,p.title,p.created AS moment,'' AS detail,'' AS anchor FROM community_posts p WHERE p.uid=? AND p.state='public'",
        'draft':"SELECT 'draft' AS kind,p.id,p.title,p.updated AS moment,'' AS detail,'' AS anchor FROM community_posts p WHERE p.uid=? AND p.state='draft'",
        'comment':"SELECT 'comment' AS kind,p.id,p.title,m.created AS moment,SUBSTR(m.body,1,90) AS detail,m.id AS anchor FROM community_comments m JOIN community_posts p ON p.id=m.post WHERE m.uid=? AND m.state='public'",
        'join':"SELECT 'join' AS kind,p.id,p.title,m.created AS moment,m.state AS detail,'' AS anchor FROM community_participants m JOIN community_posts p ON p.id=m.post WHERE m.uid=?",
        'save':"SELECT 'save' AS kind,p.id,p.title,p.created AS moment,'' AS detail,'' AS anchor FROM community_reactions m JOIN community_posts p ON p.id=m.post WHERE m.uid=? AND m.kind='save'"
    }
    parts, values = [], []
    for k in (('post','comment','join','draft') if kind=='all' else (kind,)):
        if k=='badge':
            continue
        query=queries[k]+" AND EXISTS(SELECT 1 FROM community_boards b WHERE b.code=p.board AND b.enabled=1)"
        values.append(uid)
        if k not in ('post','draft'):
            query+=" AND p.state='public' AND NOT EXISTS(SELECT 1 FROM community_blocks x WHERE x.uid=? AND x.target=p.uid)"
            values.append(uid)
        parts.append(query)
    result=None
    if parts:
        sql='SELECT * FROM ('+' UNION ALL '.join(parts)+') events WHERE moment>=? ORDER BY moment DESC,id,kind,anchor,detail'
        result=paginate(c,sql,[*values,since],args,'timeline','/community/activity')
    return dict(kind=kind,period=period,types=TYPES,states=STATES,timeline=result)

def dashboard(c,args):
    q=args.get('q','').strip()[:100]
    pattern='%'+q+'%'
    tables={
        'posts':("SELECT p.*,u.name FROM community_posts p JOIN users u ON u.id=p.uid WHERE p.state<>'draft' AND (p.title LIKE ? OR u.name LIKE ?) ORDER BY p.created DESC,p.id",(pattern,pattern)),
        'comments':("SELECT * FROM community_comments WHERE body LIKE ? ORDER BY created DESC,id",(pattern,)),
        'reports':("SELECT * FROM community_reports WHERE reason LIKE ? OR target LIKE ? ORDER BY state DESC,created DESC,id",(pattern,pattern)),
        'users':("SELECT id,name FROM users WHERE role='reviewer' AND (name LIKE ? OR CAST(id AS TEXT)=?) ORDER BY id DESC",(pattern,q)),
        'audit':("SELECT * FROM community_audit WHERE action LIKE ? OR target LIKE ? ORDER BY created DESC,id",(pattern,pattern))
    }
    pages={key:paginate(c,sql,values,args,key,'/admin/community') for key,(sql,values) in tables.items()}
    days=args.get('days','30')
    if days not in ('7','30','90'):
        days='30'
    since=(date.fromisoformat(today())-timedelta(days=int(days)-1)).isoformat()
    def grouped(table, condition='1=1'):
        rows=c.execute(f"SELECT SUBSTR(created,1,10) AS day,COUNT(*) AS n FROM {table} WHERE created>=? AND {condition} GROUP BY SUBSTR(created,1,10)",(since,)).fetchall()
        return {row['day']:row['n'] for row in rows}
    posts=grouped('community_posts',"state='public'")
    comments=grouped('community_comments',"state='public'")
    trend=[(d,posts.get(d,0),comments.get(d,0)) for d in sorted(posts.keys()|comments.keys(),reverse=True)]
    boards=c.execute("SELECT board,COUNT(*) AS n FROM community_posts WHERE created>=? AND state='public' GROUP BY board",(since,)).fetchall()
    participation=c.execute("SELECT COUNT(*) AS n,COUNT(CASE WHEN state='done' THEN 1 END) AS done FROM community_participants WHERE created>=? AND state IN ('joined','done')",(since,)).fetchone()
    activity_counts=c.execute("""SELECT COUNT(*) AS n,COUNT(CASE WHEN first_day>=? THEN 1 END) AS newcomers
        FROM (SELECT uid,MIN(created) AS first_day,MAX(created) AS last_day FROM (
          SELECT uid,created FROM community_posts WHERE state='public'
          UNION ALL SELECT uid,created FROM community_comments WHERE state='public'
          UNION ALL SELECT uid,created FROM community_participants WHERE state IN ('joined','done')
        ) events GROUP BY uid) members WHERE last_day>=?""",(since,since)).fetchone()
    active=activity_counts['n']
    from v05_store import stamp
    restricted=c.execute("SELECT COUNT(*) AS n FROM community_limits WHERE until_at='forever' OR until_at>?",(stamp(),)).fetchone()['n']
    stale=c.execute("SELECT COUNT(*) AS n FROM community_reports WHERE state<>'done' AND created<?",
                    ((date.fromisoformat(today())-timedelta(days=6)).isoformat(),)).fetchone()['n']
    replies=c.execute("""SELECT COUNT(*) AS total, COUNT(CASE WHEN EXISTS (
        SELECT 1 FROM community_comments m WHERE m.post=p.id AND m.state='public' AND m.uid<>p.uid
        ) THEN 1 END) AS responded FROM community_posts p WHERE p.created>=? AND p.state='public'""",(since,)).fetchone()
    recruits=c.execute("SELECT COUNT(*) AS n FROM community_posts WHERE created>=? AND state='public' AND board IN ('neighbors','social')",(since,)).fetchone()['n']
    periods={}
    for day,n,m in trend:
        dt=date.fromisoformat(day)
        for unit,label in [('주간',(dt-timedelta(days=dt.weekday())).isoformat()),('월간',day[:7])]:
            values=periods.setdefault((unit,label),[0,0])
            values[0]+=n
            values[1]+=m
    reasons=c.execute("SELECT reason,COUNT(*) AS n FROM community_reports WHERE created>=? GROUP BY reason ORDER BY n DESC,reason LIMIT 10",(since,)).fetchall()
    pending=c.execute("SELECT COUNT(*) AS n FROM community_reports WHERE state<>'done'").fetchone()['n']
    return dict(pages=pages,q=q,days=days,trend=trend,active=active,participation=participation,
                breakdown=[(BOARDS.get(b['board'],b['board']),b['n']) for b in boards],
                reasons=reasons,pending=pending,restricted=restricted,stale=stale,
                newcomers=activity_counts['newcomers'],replies=replies,recruits=recruits,periods=periods,
                **{key:p['rows'] for key,p in pages.items()})
