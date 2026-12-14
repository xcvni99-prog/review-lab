"""Bounded public HTML discovery and collection; no access bypass."""
import datetime as dt, re, os, json, time, urllib.request as req, urllib.parse as up, urllib.robotparser as rp, urllib.error
from html.parser import HTMLParser
SOURCES={'리뷰노트':'https://www.reviewnote.co.kr/','레뷰':'https://www.revu.net/','디너의여왕':'https://dinnerqueen.net/','포포몬':'https://popomon.com/','미블':'https://mrblog.net/','포블로그':'https://4blog.net/','서울오빠':'https://seoulouba.co.kr/','리뷰플레이스':'https://reviewplace.co.kr/','클라우드리뷰':'https://cloudreview.co.kr/','아싸뷰':'https://assaview.co.kr/'}
AGENT='ReviewLabCollector/0.3.1'
KST=dt.timezone(dt.timedelta(hours=9))
class HTML(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.text=[];self.title=[];self.a=None;self.in_title=False;self.skip=0;self.meta={}
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t in ('script','style'):self.skip+=1
  if t=='title':self.in_title=True
  if t=='a':self.a=[a.get('href',''),[]]
  if t=='meta' and a.get('property'):self.meta[a['property']]=a.get('content','')
 def handle_endtag(self,t):
  if t in ('script','style'):self.skip=max(0,self.skip-1)
  if t=='title':self.in_title=False
  if t=='a' and self.a:self.links.append((self.a[0],' '.join(self.a[1])));self.a=None
 def handle_data(self,s):
  if self.skip:return
  s=s.strip()
  if s:self.text.append(s)
  if self.in_title:self.title.append(s)
  if self.a:self.a[1].append(s)
def parse(html):
 p=HTML();p.feed(html);return p
def deadline(text, today=None):
 today=today or dt.datetime.now(KST).date()
 # Explicit recruitment range, not review period. Infer omitted year only near today.
 date=r'(?:20\d{2}[.\-/년]\s*)?\d{1,2}[.\-/월]\s*\d{1,2}(?:일)?'
 m=re.search(r'(?:신청|모집)\s*(?:기간|마감|종료|일정)?\s*[:：]?\s*('+date+r')\s*[~～–—]\s*('+date+r')',text)
 if not m:return None
 def dates(v):
  n=list(map(int,re.findall(r'\d+',v)));out=[]
  for y in ([n[0]] if len(n)==3 else [today.year-1,today.year,today.year+1]):
   try:out.append(dt.date(y,*n[-2:]))
   except ValueError:pass
  return out
 pairs=[(a,b) for a in dates(m[1]) for b in dates(m[2]) if 0<=(b-a).days<=180]
 if not pairs:return None
 a,b=min(pairs,key=lambda pair:abs((pair[0]-today).days))
 return b.isoformat() if a<=today<=b else None

def canonical(base,href):
 u=up.urlsplit(up.urljoin(base,href));return up.urlunsplit((u.scheme,u.netloc,up.quote(u.path,safe='/:%'),up.quote(u.query,safe='=&%+;:/?'),''))
PATTERNS={'리뷰노트':r'/campaigns/\d+/?','디너의여왕':r'/taste/\d+/?','포블로그':r'/campaign/\d+/?','아싸뷰':r'/campaign\.php'}
LISTS={'리뷰노트':['/campaigns?s=endingSoon'],'디너의여왕':['/taste'],'포블로그':['/list/all'],'아싸뷰':['/campaign_list.php']}
def detail(name,url):
 u=up.urlsplit(url)
 return bool(re.fullmatch(PATTERNS.get(name,r'(?!)'),u.path) and (name!='아싸뷰' or re.fullmatch(r'\d+',up.parse_qs(u.query).get('cp_id',[''])[0])))
def card_title(name,label):
 if name=='포블로그':
  m=re.search(r'모집\s*\d+명\s+(\[[^]]+\]\s*.+?)(?=\s{2,}|$)',label)
  if m:return m[1].strip()
 return ''
class NoRedirect(req.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
opener=req.build_opener(NoRedirect())
def fetch(url):
 with opener.open(req.Request(url,headers={'User-Agent':AGENT}),timeout=12) as r:return r.read(1500000).decode(r.headers.get_content_charset() or 'utf-8','replace')
def scan(name,base):
 robots=rp.RobotFileParser();robots.parse(fetch(up.urljoin(base,'/robots.txt')).splitlines());host=up.urlsplit(base).hostname
 def get(url):
  if not robots.can_fetch(AGENT,url):raise ValueError('robots disallowed')
  time.sleep(max(2,robots.crawl_delay(AGENT) or 0));return parse(fetch(url))
 root=get(base); candidates={};errors=[];rows=[]
 def discover(p,url):
  for href,label in p.links:
   try:link=canonical(url,href);u=up.urlsplit(link)
   except ValueError:continue
   if u.scheme=='https' and u.hostname==host and detail(name,link):
    if link not in candidates or len(label)>len(candidates[link]):candidates[link]=label
 discover(root,base)
 for path in LISTS.get(name,[]):
  try:
   link=canonical(base,path);discover(get(link),link)
  except Exception as e:errors.append(type(e).__name__)
 print(json.dumps({'platform':name,'detail_candidates':len(candidates)},ensure_ascii=False),flush=True)
 for link,label in list(candidates.items())[:20]:
  try:
   p=get(link);text=' '.join(p.text);d=deadline(label) or deadline(text)
   title=p.meta.get('og:title') or ' '.join(p.title)
   if name=='포블로그':title=re.sub(r'\s*-\s*포블로그$','',title)
   if name=='디너의여왕':title=re.sub(r'^디너의여왕\s*-\s*','',title)
   if name=='리뷰노트' and ('대한민국 체험단' in title or title=='리뷰노트'):title=''
   title=title.strip() or card_title(name,label)
   if d and title:rows.append((link,title[:300],d))
   print(json.dumps({'platform':name,'url':link,'title':title[:100],'deadline':d,'card':label[:500],'detail_excerpt':text[:1500]},ensure_ascii=False),flush=True)
  except Exception as e:errors.append(type(e).__name__);print(name,link,type(e).__name__,flush=True)
 return rows,errors

def collect():
 if not os.environ.get('DATABASE_URL'):raise RuntimeError('DATABASE_URL required')
 from app import db
 for name,base in SOURCES.items():
  now=dt.datetime.now(dt.timezone.utc).isoformat();rows=[]
  try:
   rows,errors=scan(name,base);status='수집 성공' if rows else '공개 HTML 진단 완료 · 공고 미확인';status+=f' (페이지 오류 {len(errors)})' if errors else ''
  except Exception as e:status='수집 보류: '+type(e).__name__
  with db() as c:
   for link,title,d in rows:c.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen) VALUES(?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET title=excluded.title,deadline=excluded.deadline,last_seen=excluded.last_seen',(name,link,title,d,now,now))
   c.execute('INSERT INTO collection_status(source,checked,status,count) VALUES(?,?,?,?) ON CONFLICT(source) DO UPDATE SET checked=excluded.checked,status=excluded.status,count=excluded.count',(name,now,status,len(rows)))
  print(name,len(rows),status,flush=True)
if __name__=='__main__':collect()
