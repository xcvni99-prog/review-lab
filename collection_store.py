"""Transactional campaign upsert and collection audit records."""
import json

def save_collection(c,name,now,rows,status,seconds,report):
 rows=list({r[0]:r for r in rows}.values())
 existing={r[0] for r in rows if c.execute('SELECT url FROM external_campaigns WHERE url=?',(r[0],)).fetchone()}
 report.update(new=len(rows)-len(existing),updated=len(existing),valid=len(rows))
 c.execute("UPDATE external_campaigns SET hidden=1 WHERE source=? AND (title LIKE '%파트너스 포스팅 이벤트%' OR title LIKE '%회원가입 이벤트%' OR title LIKE '%연말 결산%')",(name,))
 for link,title,d,*extra in rows:c.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen,image,capacity,applicants,benefit,fee,region,channel,kind) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET title=excluded.title,deadline=excluded.deadline,last_seen=excluded.last_seen,image=COALESCE(NULLIF(excluded.image,\'\'),external_campaigns.image),capacity=COALESCE(excluded.capacity,external_campaigns.capacity),applicants=COALESCE(excluded.applicants,external_campaigns.applicants),benefit=COALESCE(NULLIF(excluded.benefit,\'\'),external_campaigns.benefit),fee=COALESCE(excluded.fee,external_campaigns.fee),region=COALESCE(NULLIF(excluded.region,\'\'),external_campaigns.region),channel=COALESCE(NULLIF(excluded.channel,\'\'),external_campaigns.channel),kind=COALESCE(NULLIF(excluded.kind,\'\'),external_campaigns.kind)',(name,link,title,d,now,now,*extra))
 c.execute('INSERT INTO collection_details(source,checked,report) VALUES(?,?,?)',(name,now,json.dumps(report,ensure_ascii=False)))
 c.execute('INSERT INTO collection_metrics(source,checked,seconds,saved) VALUES(?,?,?,?)',(name,now,seconds,len(rows)))
 c.execute('INSERT INTO collection_runs(source,checked,status,count) VALUES(?,?,?,?)',(name,now,status,len(rows)))
 c.execute('INSERT INTO collection_status(source,checked,status,count) VALUES(?,?,?,?) ON CONFLICT(source) DO UPDATE SET checked=excluded.checked,status=excluded.status,count=excluded.count',(name,now,status,len(rows)))
 return rows,report


def validate_test_storage(name,rows):
 """Store actual diagnostic rows twice in an isolated temporary SQLite database."""
 import datetime as dt
 import os
 import tempfile
 if os.environ.get('DATABASE_URL'):
  raise RuntimeError('DATABASE_URL must be unset for diagnostics')
 if not rows:
  raise ValueError('no live rows to store')
 with tempfile.TemporaryDirectory(prefix='reviewlab-diagnostic-') as tmp:
  db_path=os.path.join(tmp,'isolated.db')
  previous=os.environ.get('DB_PATH')
  os.environ['DB_PATH']=db_path
  try:
   import app
   import importlib
   importlib.reload(app)
   if app.DATABASE_URL or app.DB!=db_path:raise RuntimeError('unsafe database configuration')
   now=dt.datetime.now(dt.timezone.utc).isoformat()
   with app.db() as c:
    marker='https://example.invalid/diagnostic-preservation-marker'
    c.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen) VALUES(?,?,?,?,?,?)',('test-only',marker,'보존 검증','2099-01-01',now,now))
    _,first=save_collection(c,name,now,rows,'diagnostic only',0,{})
    _,second=save_collection(c,name,now,rows,'diagnostic only',0,{})
    count=c.execute('SELECT COUNT(*) AS n FROM external_campaigns WHERE source=?',(name,)).fetchone()['n']
    preserved=c.execute('SELECT url FROM external_campaigns WHERE url=?',(marker,)).fetchone() is not None
    expected=len({r[0] for r in rows})
    if count!=expected or first['new']!=expected or second['new']!=0 or second['updated']!=expected or not preserved:
     raise RuntimeError('isolated upsert verification failed')
   return {'status':'passed','stored':count,'first_new':first['new'],'repeat_updated':second['updated'],'existing_data_preserved':preserved,'database':'temporary SQLite (no production writes)'}
  finally:
   if previous is None:os.environ.pop('DB_PATH',None)
   else:os.environ['DB_PATH']=previous
