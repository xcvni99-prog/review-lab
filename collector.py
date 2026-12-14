"""Public structured campaign collection; no authentication or bypass."""
import json,re,time,urllib.request,urllib.parse,urllib.robotparser,datetime,os
from html.parser import HTMLParser
from app import db
SOURCES={'리뷰노트':'https://www.reviewnote.co.kr/','레뷰':'https://www.revu.net/','디너의여왕':'https://dinnerqueen.net/','포포몬':'https://popomon.com/','미블':'https://mrblog.net/','포블로그':'https://4blog.net/','서울오빠':'https://seoulouba.co.kr/','리뷰플레이스':'https://reviewplace.co.kr/','클라우드리뷰':'https://cloudreview.co.kr/','아싸뷰':'https://assaview.co.kr/'}
AGENT='ReviewLabCollector/0.3'
class Parser(HTMLParser):
 def __init__(self):super().__init__();self.active=False;self.parts=[];self.docs=[]
 def handle_starttag(self,tag,attrs):
  if tag=='script' and dict(attrs).get('type')=='application/ld+json':self.active=True;self.parts=[]
 def handle_data(self,data):
  if self.active:self.parts.append(data)
 def handle_endtag(self,tag):
  if tag=='script' and self.active:
   self.active=False
   try:self.docs.append(json.loads(''.join(self.parts)))
   except ValueError:pass

def walk(obj):
 if isinstance(obj,dict):
  yield obj
  for v in obj.values():yield from walk(v)
 elif isinstance(obj,list):
  for v in obj:yield from walk(v)
def parse(html,base):
 p=Parser();p.feed(html);seen=set()
 for d in walk(p.docs):
  types=d.get('@type',[]);types=[types] if isinstance(types,str) else types
  if not isinstance(types,list) or not set(types)&{'Event','SocialEvent','BusinessEvent'}:continue
  title=d.get('name');url=d.get('url');end=d.get('endDate')
  if not all(isinstance(x,str) and x.strip() for x in (title,url,end)):continue
  url=urllib.parse.urljoin(base,url);u=urllib.parse.urlsplit(url)
  if u.scheme!='https' or u.hostname!=urllib.parse.urlsplit(base).hostname or url==base or url in seen:continue
  if not re.search('체험단|기자단|리뷰어 모집',title):continue
  try:deadline=datetime.date.fromisoformat(end[:10]).isoformat()
  except ValueError:continue
  seen.add(url);yield (url,title[:300],deadline)
def fetch(url):
 with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':AGENT}),timeout=20) as r:
  if r.status!=200:raise ValueError('HTTP '+str(r.status))
  return r.read(2_000_000).decode('utf-8','replace')
def collect():
 if not os.environ.get('DATABASE_URL'):raise RuntimeError('DATABASE_URL required for scheduled collection')
 for name,url in SOURCES.items():
  count=0;status='';now=datetime.datetime.now(datetime.timezone.utc).isoformat()
  try:
   robots=urllib.robotparser.RobotFileParser();robots.parse(fetch(urllib.parse.urljoin(url,'/robots.txt')).splitlines())
   if not robots.can_fetch(AGENT,url):raise ValueError('robots.txt disallows collection')
   time.sleep(max(2,robots.crawl_delay(AGENT) or 0));rows=list(parse(fetch(url),url))
   with db() as c:
    for link,title,deadline in rows:
     c.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen) VALUES(?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET title=excluded.title,deadline=excluded.deadline,last_seen=excluded.last_seen',(name,link,title,deadline,now,now))
   count=len(rows);status='수집 성공' if count else '지원되는 공개 구조화 공고 없음'
  except Exception as e:status='수집 보류: '+type(e).__name__+' '+str(e)[:150]
  with db() as c:c.execute('INSERT INTO collection_status(source,checked,status,count) VALUES(?,?,?,?) ON CONFLICT(source) DO UPDATE SET checked=excluded.checked,status=excluded.status,count=excluded.count',(name,now,status,count))
  print(name,count,status,flush=True)
if __name__=='__main__':collect()
