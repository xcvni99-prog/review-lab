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
def deadline(text):
 m=re.search(r'(?:신청\s*(?:기간|마감|종료)|모집\s*(?:기간|마감|종료))\s*[:：]?\s*((?:20\d{2}[.\-/년]\s*)?\d{1,2}[.\-/월]\s*\d{1,2}(?:일)?(?:\s*[~～–]\s*(?:20\d{2}[.\-/년]\s*)?\d{1,2}[.\-/월]\s*\d{1,2}(?:일)?)?)',text)
 if not m:return None
 nums=list(map(int,re.findall(r'\d+',re.split('[~～–]',m[1])[-1])))
 today=dt.datetime.now(KST).date()
 try:return dt.date(*(nums if len(nums)==3 else [today.year]+nums)).isoformat() if len(nums)==3 else None
 except ValueError:return None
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
 root=get(base); candidates=[];seen={base};rows=[];errors=[]
 def links(p,url):
  for href,label in p.links:
   link=up.urljoin(url,href);u=up.urlsplit(link);link=up.urlunsplit((u.scheme,u.netloc,u.path,u.query,''))
   if u.scheme!='https' or u.hostname!=host or link in seen:continue
   if re.search(r'campaign|review|experience|event|detail|view|/c/|체험단|기자단|모집',u.path+' '+label,re.I):
    if re.search(r'login|logout|register|privacy|terms|delete|apply|สมัคร',u.path,re.I):continue
    seen.add(link);candidates.append((link,label[:100]))
 links(root,base)
 print(json.dumps({'platform':name,'root_links':len(root.links),'candidates':candidates[:20]},ensure_ascii=False),flush=True)
 for i in range(12):
  if i>=len(candidates):break
  link,label=candidates[i]
  try:
   p=get(link);text=' '.join(p.text);d=deadline(text);title=p.meta.get('og:title') or ' '.join(p.title)
   if d and title and re.search(r'신청|모집',text) and re.search(r'체험단|기자단|캠페인|리뷰어',text):
    if d>=dt.datetime.now(KST).date().isoformat():rows.append((link,title[:300],d))
   else:links(p,link)
   print(json.dumps({'platform':name,'url':link,'title':title[:100],'deadline':d,'links':len(p.links)},ensure_ascii=False),flush=True)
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
