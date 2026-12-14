"""Read-only external campaign filtering, shared by production and SQL tests."""
import datetime as dt

def build_query(today,q,source,region,channel,kind,tab,mode,status,uid):
 sql="SELECT * FROM external_campaigns WHERE hidden=0 AND title NOT LIKE '%파트너스 포스팅 이벤트%' AND title NOT LIKE '%회원가입 이벤트%' AND title NOT LIKE '%연말 결산%'";args=[]
 if status!='all':sql+=' AND deadline'+('>=?' if status=='active' else '<?');args.append(today.isoformat())
 def literal_like(value):return '%'+value.replace('!','!!').replace('%','!%').replace('_','!_')+'%'
 for word in q.split()[:8]:
  sql+=" AND (title LIKE ? ESCAPE '!' OR benefit LIKE ? ESCAPE '!' OR region LIKE ? ESCAPE '!')";args.extend([literal_like(word)]*3)
 for field,value in [('region',region),('channel',channel)]:
  if value:sql+=" AND "+field+" LIKE ? ESCAPE '!'";args.append(literal_like(value))
 for field,value in [('source',source),('kind',kind)]:
  if value:sql+=' AND '+field+'=?';args.append(value)
 if tab=='closing':sql+=' AND deadline<=?';args.append((today+dt.timedelta(days=3)).isoformat())
 if tab=='new':sql+=' AND first_seen>=?';args.append((dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=1)).isoformat())
 if tab=='under':sql+=' AND applicants<capacity AND capacity>0'
 if tab=='paid':sql+=' AND fee>0'
 if tab=='saved':
  if uid is None:raise ValueError('saved filter requires a user')
  sql+=' AND url IN (SELECT url FROM external_favorites WHERE uid=?)';args.append(uid)
 order={'closing':'deadline ASC,url ASC','fee':'CASE WHEN fee IS NULL THEN 1 ELSE 0 END,fee DESC,url ASC','ratio':'CASE WHEN capacity>0 AND applicants IS NOT NULL THEN 0 ELSE 1 END,1.0*applicants/NULLIF(capacity,0) ASC,url ASC'}.get(mode,'first_seen DESC,url ASC')
 return sql,args,order
