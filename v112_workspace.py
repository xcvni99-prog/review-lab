"""Read-only workspace summaries. All member queries are scoped to the authenticated ID."""
from external_query import ACTIVE_SOURCE
from datetime import date, timedelta
import v05_store as s
import v06_store as v

JOB_STATES = ('working','submitted','revision','completed','cancelled')

def groups(rows, key, states):
    counts = dict.fromkeys(states, 0)
    for row in rows:
        value = row[key]
        if value in counts:
            counts[value] += 1
    return counts

def job_rows(c, uid, state='', q='', order='recent', today=None):
    today = today or s.today()
    rows = [dict(r) for r in c.execute('SELECT j.*,a.name AS advertiser_name,b.name AS reviewer_name FROM v06_jobs j JOIN users a ON a.id=j.advertiser JOIN users b ON b.id=j.reviewer WHERE j.advertiser=? OR j.reviewer=? ORDER BY j.id DESC',(uid,uid)).fetchall()]
    for r in rows:
        r['partner'] = r['reviewer_name'] if r['advertiser']==uid else r['advertiser_name']
        r['overdue'] = bool(r['due'] and r['due'] < today and r['status'] in ('working','revision'))
        r['next_action'] = ({'working':'진행 상황 확인','submitted':'제출물 검토','revision':'수정 진행 확인'} if r['advertiser']==uid else {'working':'콘텐츠 준비','submitted':'검토 결과 확인','revision':'수정 요청 확인'}).get(r['status'],{'completed':'완료 내역','cancelled':'취소 내역'}.get(r['status'],'상태 확인'))
    counts = groups(rows,'status',JOB_STATES)
    overdue = sum(r['overdue'] for r in rows)
    if state == 'overdue': rows = [r for r in rows if r['overdue']]
    elif state in JOB_STATES: rows = [r for r in rows if r['status']==state]
    q = q.strip().casefold()[:200]
    if q: rows = [r for r in rows if q in ((r['title'] or '')+' '+(r['partner'] or '')).casefold()]
    if order=='due': rows.sort(key=lambda r:(not bool(r['due']),r['due'] or '',-r['id']))
    elif order=='reward': rows.sort(key=lambda r:(-r['reward'],-r['id']))
    return rows,counts,overdue

def campaign_rows(c,uid, today=None):
    today=today or s.today()
    rows=[dict(r) for r in c.execute("SELECT c.*,m.status,m.opens,m.closes,(SELECT COUNT(*) FROM v05_applications a WHERE a.cid=c.id AND a.status!='cancelled') AS applicants,(SELECT COUNT(*) FROM v05_applications a WHERE a.cid=c.id AND a.status='applied') AS pending,(SELECT COUNT(*) FROM v05_applications a WHERE a.cid=c.id AND a.status IN ('selected','submitted','completed')) AS selected,(SELECT COUNT(*) FROM v05_applications a WHERE a.cid=c.id AND a.status='completed') AS completed FROM campaigns c LEFT JOIN v05_campaigns m ON m.cid=c.id WHERE c.owner=? ORDER BY c.id DESC",(uid,)).fetchall()]
    for r in rows:
        r['phase']='closed' if r['status']=='closed' or (r['closes'] and r['closes']<today) else 'scheduled' if r['opens'] and r['opens']>today else 'open'
        r['fill']=min(100,round(r['selected']*100/r['capacity'])) if r['capacity'] and r['capacity']>0 else None
    return rows

def member_summary(c,uid,role):
    rows,states,overdue=job_rows(c,uid)
    incoming=s.count(c,"SELECT COUNT(*) AS n FROM proposals WHERE receiver=? AND status='대기'",(uid,))
    outgoing=s.count(c,"SELECT COUNT(*) AS n FROM proposals WHERE sender=? AND status='대기'",(uid,))
    confirmed=s.one(c,'SELECT COALESCE(SUM(r.amount),0) AS n FROM v07_rewards r JOIN v06_jobs j ON j.id=r.jid WHERE j.reviewer=?',(uid,))['n'] if role=='reviewer' else None
    due_limit=(date.fromisoformat(s.today())+timedelta(days=7)).isoformat()
    due=[r for r in rows if r['status'] in ('working','revision','submitted') and r['due'] and r['due']<=due_limit]
    due.sort(key=lambda r:(r['due'],r['id']))
    return dict(states=states,overdue=overdue,incoming=incoming,outgoing=outgoing,confirmed=confirmed,upcoming=due[:8],active=sum(states[k] for k in ('working','revision','submitted')))

def admin_summary(c):
    # Authorization is enforced by the caller; no member-identifying data is selected.
    def n(table, condition=''):
        return s.count(c,'SELECT COUNT(*) AS n FROM '+table+condition)
    return {'members':n('users'),'campaigns':n('campaigns'),'jobs':n('v06_jobs'),'external':n('external_campaigns',' WHERE '+ACTIVE_SOURCE),
            'support':n('v10_support'," WHERE status='open'"),'reports':n('v07_reports'," WHERE status='open'"),
            'ads':n('v05_ads'," WHERE status='pending'"),'payment_review':s.count(c,'SELECT COUNT(*) AS n FROM rl_payment_review r WHERE NOT EXISTS (SELECT 1 FROM rl_payment_review_notes t WHERE t.id=r.id)'),
            'members_by_plan':c.execute('SELECT role,plan,COUNT(*) AS n FROM users GROUP BY role,plan ORDER BY role,plan').fetchall(),
            'jobs_by_state':c.execute('SELECT status,COUNT(*) AS n FROM v06_jobs GROUP BY status ORDER BY status').fetchall()}
