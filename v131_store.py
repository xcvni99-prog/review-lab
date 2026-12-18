"""Private history, explainable matching and favorite deadline reminders."""
from external_query import ACTIVE_SOURCE
from datetime import date, timedelta
from hashlib import sha256
from urllib.parse import urlsplit, urlencode
import json
from external_query import build_query
from v05_store import today, stamp, lock_user, categories
from v111_search import saved, normalize
from v12_accounts import metadata

HISTORY_LIMIT=50

def migrate(c):
    c.execute('CREATE TABLE IF NOT EXISTS v131_history(uid BIGINT NOT NULL,url TEXT NOT NULL,viewed TEXT NOT NULL,PRIMARY KEY(uid,url))')
    c.execute('CREATE INDEX IF NOT EXISTS v131_history_time ON v131_history(uid,viewed)')

def safe_url(url):
    try:
        p=urlsplit(url)
        return bool(p.scheme=='https' and p.hostname and not p.username and not p.password and not any(ord(x)<33 or x=='\\' for x in url))
    except ValueError:return False

def visit_link(url):return '/external/visit?'+urlencode({'url':url})

def active_query(day):return build_query(day,'','','','','','all','all','active',None)[:2]

def lookup(c,url):
    if not safe_url(url):return None
    return c.execute('SELECT * FROM external_campaigns WHERE '+ACTIVE_SOURCE+' AND url=? AND hidden=0',(url,)).fetchone()

def record(c,uid,url):
    if not lookup(c,url):return False
    lock_user(c,uid)
    c.execute('INSERT INTO v131_history VALUES(?,?,?) ON CONFLICT(uid,url) DO UPDATE SET viewed=excluded.viewed',(uid,url,stamp()))
    c.execute('DELETE FROM v131_history WHERE uid=? AND url NOT IN (SELECT url FROM v131_history WHERE uid=? ORDER BY viewed DESC,url ASC LIMIT ?)',(uid,uid,HISTORY_LIMIT))
    return True

def clear(c,uid,url=None):
    lock_user(c,uid)
    if url is None:c.execute('DELETE FROM v131_history WHERE uid=?',(uid,))
    else:c.execute('DELETE FROM v131_history WHERE uid=? AND url=?',(uid,url))

def history(c,uid,limit=50):
    rows=c.execute('SELECT e.*,h.viewed FROM v131_history h JOIN external_campaigns e ON e.url=h.url WHERE h.uid=? AND e.'+ACTIVE_SOURCE+' AND e.hidden=0 ORDER BY h.viewed DESC,h.url ASC LIMIT ?',(uid,limit)).fetchall()
    return [dict(r,visit=visit_link(r['url'])) for r in map(dict,rows) if safe_url(r['url'])]

def recommendations(c,uid,day=None,limit=12):
    day=day or date.fromisoformat(today());u=c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
    if not u or u['role']!='reviewer':return []
    preference=c.execute('SELECT prefs FROM v182_pref WHERE uid=?',(uid,)).fetchone()
    if preference and json.loads(preference['prefs']).get('off'):return []
    p=c.execute('SELECT categories FROM v05_profiles WHERE uid=?',(uid,)).fetchone()
    cats=set(categories(p['categories']) if p else [])
    if u['category']:cats.add(u['category'])
    signals={k:set() for k in ('region','channel','kind')}
    for k in ('region','channel'):
        if u[k]:signals[k].add(u[k])
    for r in c.execute('SELECT e.region,e.channel,e.kind FROM external_favorites f JOIN external_campaigns e ON e.url=f.url WHERE f.uid=? AND e.'+ACTIVE_SOURCE+' AND e.hidden=0 LIMIT 100',(uid,)).fetchall():
        for k in signals:
            if r[k]:signals[k].add(r[k])
    base,args=active_query(day)
    # Saved searches are evaluated using the same production filters, including advanced conditions.
    scores={}
    for p in saved(c,uid):
        try:f=normalize(json.loads(p['filters']))
        except (ValueError,TypeError):continue
        if not any(f.get(k) for k in ('q','source','region','channel','kind','district','fee_min','fee_max','capacity_min','applicants_max','deadline_days','ratio_max','include','exclude','paid_only','under_only','known_ratio')) and f['tab']=='all':continue
        q,a,o=build_query(day,f['q'],f['source'],f['region'],f['channel'],f['kind'],f['tab'],f['mode'],'active',uid,f)
        for row in c.execute(q+' ORDER BY '+o+' LIMIT 100',a).fetchall():scores[row['url']]=True
    rows=c.execute(base+' ORDER BY first_seen DESC,url ASC LIMIT 1000',args).fetchall()
    result=[]
    for r in map(dict,rows):
        if not safe_url(r['url']):continue
        reasons=[];score=0
        if r['url'] in scores:score+=5;reasons.append('저장 검색 조건 일치')
        for k,label in [('region','활동·관심 지역'),('channel','활동·관심 채널'),('kind','관심 체험 형태')]:
            value=r[k] or ''
            if value and any(x and (x in value or value in x) for x in signals[k]):score+=2;reasons.append(label+' 일치')
        if any(x in ((r['title'] or '')+' '+(r['benefit'] or '')) for x in cats):score+=2;reasons.append('활동 분야 키워드 일치')
        if score:result.append(dict(r,score=score,reasons=reasons,visit=visit_link(r['url'])))
    return sorted(result,key=lambda r:(-r['score'],r['deadline'],r['url']))[:limit]

def deadlines(c,uid,day=None):
    day=day or date.fromisoformat(today());base,args=active_query(day)
    rows=c.execute(base+' AND url IN (SELECT url FROM external_favorites WHERE uid=?) AND deadline<=? ORDER BY deadline,url',args+[uid,(day+timedelta(days=3)).isoformat()]).fetchall()
    out=[]
    for r in map(dict,rows):
        try:days=(date.fromisoformat(r['deadline'])-day).days
        except (ValueError,TypeError):continue
        if not safe_url(r['url']):continue
        key='favorite-due:'+sha256((r['url']+'|'+r['deadline']).encode()).hexdigest()
        out.append(dict(key=key,title=r['title']+' · '+('오늘 마감' if days==0 else f'D-{days} 마감'),link='/external?tab=saved',kind='관심 공고 마감'))
    return out

def completeness(c,u):
    uid=u['id'];p=c.execute('SELECT * FROM v05_profiles WHERE uid=?',(uid,)).fetchone();p=dict(p) if p else {};m=metadata(c,uid)
    sns=c.execute("SELECT 1 FROM v05_channels WHERE uid=? AND url<>'' LIMIT 1",(uid,)).fetchone()
    portfolio=c.execute('SELECT 1 FROM v05_portfolio WHERE uid=? LIMIT 1',(uid,)).fetchone()
    checks=[('기본 회원정보',bool(u['name'] and u['email']),'/account'),('소개 작성',bool(p.get('bio','').strip()),'/profile'),('활동 분야 및 지역',bool(u['category'] and u['region']),'/profile'),('공개 프로필 설정',bool(u['public']),'/profile')]
    if u['role']=='advertiser':checks.extend([('업체명 및 업종',bool(m['business'] and m['industry']),'/account'),('업체 웹사이트 또는 SNS',bool(p.get('website') or sns),'/profile')])
    else:checks.extend([('SNS 채널 등록',bool(sns),'/profile'),('포트폴리오 등록',bool(portfolio),'/portfolio')])
    return dict(percent=round(sum(x[1] for x in checks)*100/len(checks)),checks=checks)
