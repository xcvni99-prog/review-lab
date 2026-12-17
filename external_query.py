"""Read-only external campaign filtering, shared by production and SQL tests."""
import datetime as dt

# Keep archived rows intact while excluding them before counting or paging.
RETIRED_SOURCE = '서울오빠'
ACTIVE_SOURCE = f"source <> '{RETIRED_SOURCE}'"

def build_query(today,q,source,region,channel,kind,tab,mode,status,uid,advanced=None):
 sql="SELECT * FROM external_campaigns WHERE "+ACTIVE_SOURCE+" AND hidden=0 AND title NOT LIKE '%파트너스 포스팅 이벤트%' AND title NOT LIKE '%회원가입 이벤트%' AND title NOT LIKE '%연말 결산%'";args=[]
 if status!='all':sql+=' AND deadline'+('>=?' if status=='active' else '<?');args.append(today.isoformat())
 def literal_like(value):return '%'+value.replace('!','!!').replace('%','!%').replace('_','!_')+'%'
 for word in q.split()[:8]:
  sql+=" AND (title LIKE ? ESCAPE '!' OR benefit LIKE ? ESCAPE '!' OR region LIKE ? ESCAPE '!')";args.extend([literal_like(word)]*3)
 for field,value in [('region',region)]:
  if value:sql+=" AND "+field+" LIKE ? ESCAPE '!'";args.append(literal_like(value))
 if channel:
  for ch in (('블로그','클립') if channel=='블로그+클립' else (channel,)):
   sql+=" AND channel LIKE ? ESCAPE '!'";args.append(literal_like(ch))
 district=(advanced or {}).get('district','')
 if district:
  sql+=" AND (region LIKE ? ESCAPE '!' OR region LIKE ? ESCAPE '!')";args.extend([literal_like(district),literal_like(district[:-1])])
 for field,value in [('source',source),('kind',kind)]:
  if value:sql+=' AND '+field+'=?';args.append(value)
 if tab=='closing':sql+=' AND deadline<=?';args.append((today+dt.timedelta(days=3)).isoformat())
 if tab=='new':sql+=' AND first_seen>=?';args.append((dt.datetime.now(dt.timezone.utc)-dt.timedelta(days=1)).isoformat())
 if tab=='under':sql+=' AND applicants<capacity AND capacity>0'
 if tab=='paid':sql+=' AND fee>0'
 if tab=='saved':
  if uid is None:raise ValueError('saved filter requires a user')
  sql+=' AND url IN (SELECT url FROM external_favorites WHERE uid=?)';args.append(uid)
 # Additional constraints only use verified values; unknown data is excluded.
 a=advanced or {}
 for key,field,op in [('fee_min','fee','>='),('fee_max','fee','<='),('capacity_min','capacity','>='),('applicants_max','applicants','<=')]:
  if a.get(key) not in (None,''):sql+=' AND '+field+op+'?';args.append(int(a[key]))
 if a.get('deadline_days') not in (None,''):
  sql+=' AND deadline>=? AND deadline<=?';args.extend([today.isoformat(),(today+dt.timedelta(days=int(a['deadline_days']))).isoformat()])
 if a.get('paid_only')=='1':sql+=' AND fee>0'
 if a.get('under_only')=='1':sql+=' AND capacity>0 AND applicants>=0 AND applicants<capacity'
 if a.get('known_ratio')=='1' or a.get('ratio_max') not in (None,''):
  sql+=' AND capacity>0 AND applicants>=0'
  if a.get('ratio_max') not in (None,''):sql+=' AND 1.0*applicants/NULLIF(capacity,0)<=?';args.append(float(a['ratio_max']))
 for key,negate in [('include',False),('exclude',True)]:
  for word in a.get(key,'').split()[:8]:
   sql+=' AND '+('NOT ' if negate else '')+"(title LIKE ? ESCAPE '!' OR COALESCE(benefit,'') LIKE ? ESCAPE '!' OR COALESCE(region,'') LIKE ? ESCAPE '!')";args.extend([literal_like(word)]*3)
 order={'closing':'deadline ASC,url ASC','fee':'CASE WHEN fee IS NULL THEN 1 ELSE 0 END,fee DESC,url ASC','ratio':'CASE WHEN capacity>0 AND applicants IS NOT NULL THEN 0 ELSE 1 END,1.0*applicants/NULLIF(capacity,0) ASC,url ASC'}.get(mode,'first_seen DESC,url ASC')
 return sql,args,order
