"""Bounded public HTML discovery and collection; no access bypass."""
from concurrent.futures import ThreadPoolExecutor
import datetime as dt, re, os, json, time, urllib.request as req, urllib.parse as up, urllib.robotparser as rp, urllib.error
from html.parser import HTMLParser
from campaign_normalize import relative_deadline, recruitment_counts, reward_points, campaign_kind
from public_cards import extract_cards
import platform_cards
from cloudreview import campaign_fields
from collection_store import save_collection
SOURCES={'리뷰노트':'https://www.reviewnote.co.kr/','레뷰':'https://www.revu.net/','디너의여왕':'https://dinnerqueen.net/','포포몬':'https://popomon.com/','미블':'https://www.mrblog.net/','포블로그':'https://4blog.net/','서울오빠':'https://www.seoulouba.co.kr/','리뷰플레이스':'https://reviewplace.co.kr/','클라우드리뷰':'https://cloudreview.co.kr/','아싸뷰':'https://assaview.co.kr/'}
AGENT='ReviewLabCollector/0.4'
KST=dt.timezone(dt.timedelta(hours=9))
class HTML(HTMLParser):
 def __init__(self):super().__init__();self.links=[];self.text=[];self.title=[];self.a=None;self.in_title=False;self.skip=0;self.meta={};self.scripts=[];self.script=None;self.headings=[];self.heading=None
 def handle_starttag(self,t,attrs):
  a=dict(attrs)
  if t in ('script','style'):self.skip+=1
  if t=='script' and (a.get('type') in ('application/json','application/ld+json') or a.get('id')=='__NEXT_DATA__'):self.script=[]
  if t=='title':self.in_title=True
  if t in ('h1','h2','h3'):self.heading=[]
  if t=='a':self.a=[a.get('href',''),[]]
  if t=='img' and self.a and a.get('alt'):self.a[1].append(a['alt'])
  if t=='meta' and (a.get('property') or a.get('name')):self.meta[a.get('property') or a.get('name')]=a.get('content','')
 def handle_endtag(self,t):
  if t in ('script','style'):self.skip=max(0,self.skip-1)
  if t=='script' and self.script is not None:self.scripts.append(''.join(self.script));self.script=None
  if t=='title':self.in_title=False
  if t in ('h1','h2','h3') and self.heading is not None:
   self.headings.append(' '.join(self.heading));self.heading=None
  if t=='a' and self.a:self.links.append((self.a[0],' '.join(self.a[1])));self.a=None
 def handle_data(self,s):
  if self.script is not None:self.script.append(s)
  if self.skip:return
  s=s.strip()
  if s:self.text.append(s)
  if self.in_title:self.title.append(s)
  if self.heading is not None:self.heading.append(s)
  if self.a:self.a[1].append(s)
def parse(html):
 p=HTML();p.feed(html);p.raw_html=html;return p
def deadline(text, today=None):
 today=today or dt.datetime.now(KST).date()
 # Explicit recruitment range, not review period. Infer omitted year only near today.
 date=r'(?:20\d{2}[.\-/년]\s*)?\d{1,2}[.\-/월]\s*\d{1,2}(?:일)?'
 m=re.search(r'(?:신청|모집)\s*(?:기간|마감|종료|일정)?\s*[:：]?\s*('+date+r')\s*[~～–—]\s*('+date+r')',text)
 if not m:
  m=re.search(r'(?:신청|모집)\s*(?:기간|일정)?\s*[:：]?\s*('+date+r')\s*(?:부터|[-~～–—])\s*('+date+r')',text)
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
PATTERNS={'리뷰노트':r'/campaigns/\d+/?','디너의여왕':r'/taste/\d+/?','포블로그':r'/campaign/\d+/?','아싸뷰':r'/campaign\.php','레뷰':r'/campaigns?/\d+/?','포포몬':r'/campaigns?/\d+/?','클라우드리뷰':r'/(?:campaign/(?:detail|view2)|campaigns?|review)/\d+/?','미블':r'/(?:campaigns?|review)/\d+/?','서울오빠':r'/campaign/?','리뷰플레이스':r'/pr/?'}
LISTS={'클라우드리뷰':['/campaign/blog','/campaign/buy','/campaign/instagram','/campaign/short','/campaign/up'],'레뷰':['/category/제품','/category/지역','/category/오늘오픈'],'서울오빠':['/campaign/?cat=377'],'리뷰플레이스':['/pr/?ct1=제품'],'리뷰노트':['/campaigns','/campaigns?sort=TODAY','/campaigns?sort=VISIT'],'디너의여왕':['/taste','/taste?ct=기자단'],'포블로그':['/list/all','/list/all/reporter'],'아싸뷰':['/campaign_list.php','/campaign_list.php?type=area','/campaign_list.php?type=product','/campaign_list.php?type=reporter']}
def detail(name,url):
 u=up.urlsplit(url)
 key={'아싸뷰':'cp_id','서울오빠':'c','리뷰플레이스':'id'}.get(name)
 return bool(re.fullmatch(PATTERNS.get(name,r'(?!)'),u.path) and (not key or re.fullmatch(r'\d+',up.parse_qs(u.query).get(key,[''])[0])))
def card_title(name,label):
 if name=='포블로그':
  m=re.search(r'모집\s*\d+명\s+(\[[^]]+\]\s*.+?)(?=\s{2,}|$)',label)
  if m:return m[1].strip()
 return ''
def platform_deadline(name,text,today=None):
 today=today or dt.datetime.now(KST).date()
 if name=='디너의여왕':
  # Public schedule table: application range precedes announcement/review dates.
  m=re.search(r'신청\s*기간\s*발표\s*날짜\s*리뷰\s*기간\s*(\d{2,4}[.]\d{1,2}[.]\d{1,2})\s*[~～–—-]\s*(\d{2,4}[.]\d{1,2}[.]\d{1,2})',text)
  if m:
   try:
    def parse_date(v):
     y,mo,day=map(int,v.split('.'));return dt.date(y+2000 if y<100 else y,mo,day)
    a,b=map(parse_date,m.groups())
    return b.isoformat() if a<=today<=b and (b-a).days<=180 else None
   except ValueError:return None
  m=re.search(r'신청\s*기간이\s*(\d{1,3})일\s*남았어요',text)
  if m:return (today+dt.timedelta(days=int(m[1]))).isoformat() if int(m[1])<=180 else None
  return None
 if name=='클라우드리뷰':text=re.sub(r'(?<![\d.])(\d{2})[.](\d{1,2})[.](\d{1,2})(?!\d)',r'20\1.\2.\3',text)
 if name=='서울오빠':text=re.sub(r'(?<![\d-])(\d{2})-(\d{2})-(\d{2})(?!\d)',r'20\1-\2-\3',text)
 d=deadline(text,today)
 if d:return d
 # Do not replace an explicitly ended recruitment range with unrelated relative text.
 if re.search(r'(?:신청|모집)\s*(?:기간|일정)?\s*[:：]?\s*\d[^~～]{0,18}[~～]',text):return None
 # Explicit single closing date; never infer from review or selection dates.
 m=re.search(r'(?:신청|모집)\s*(?:마감|종료)(?:일|일자)?\s*[:：]?\s*(?:(20\d{2})[.\-/년]\s*)?(\d{1,2})[.\-/월]\s*(\d{1,2})(?:일)?',text)
 if m:
  try:
   date=dt.date(int(m[1]) if m[1] else today.year,int(m[2]),int(m[3]))
   if not m[1] and (date-today).days < -300:date=date.replace(year=today.year+1)
   if 0<=(date-today).days<=180:return date.isoformat()
  except ValueError:pass
 return relative_deadline(text,today)

def detail_deadline(name,text,label,today=None):
 d=platform_deadline(name,text,today)
 if d or name=='디너의여왕':return d
 if re.search(r'(?:신청|모집)\s*(?:기간|일정|마감|종료)\s*[:：]?\s*\d|모집\s*종료|신청\s*종료',text):return None
 return platform_deadline(name,label,today)

def campaign_title(name,p,label):
 if name=='클라우드리뷰':
  fields=campaign_fields(' '.join(p.text),label)
  if fields:return fields['title']
 title=(p.meta.get('og:title') or ' '.join(p.title)).strip()
 title=re.sub(r'^디너의여왕\s*[-–]\s*|\s*[-–]\s*포블로그$','',title).strip()
 if name=='리뷰노트' and ('대한민국 체험단' in title or title=='리뷰노트'):
  title=''
  # Only accept a labelled campaign title, not an entire navigation/card string.
  m=re.search(r'(?:공고명|캠페인명|체험단명)\s*[:：]\s*(.{3,150}?)(?=\s+(?:신청|모집|마감)|$)',label)
  if m:title=m[1].strip()
 if name in ('서울오빠','리뷰플레이스'):
  headings=[h for h in p.headings if h.startswith('[') and 3<len(h)<160]
  if headings:title=headings[0]
  elif label:
   title=label.split(' 신청 ')[0].split(' 오늘마감')[0].strip()
   title=re.split(r'\s+D\s*-',title,maxsplit=1,flags=re.I)[0].strip()
  else:return ''
  if '중개플랫폼' in title or '당신의 리뷰가' in title:return ''
 if name=='아싸뷰' and '간편한 체험단' in title:return ''
 if title in SOURCES or (name in ('레뷰','포포몬','클라우드리뷰') and (not title or title.lower() in ('revu','popomon','cloudreview'))):return ''
 return title or card_title(name,label)

def metadata(title,label,text,p,link):
 def number(pattern):
  for value in (label,text):
   m=re.search(pattern,value)
   if m:return int(m[1].replace(',',''))
  return None
 capacity=number(r'모집\s*(?:인원|정원)?\s*[:：]?\s*([0-9,]+)\s*명')
 applicants=number(r'신청\s*(?:인원|자|자수)?\s*[:：]?\s*([0-9,]+)\s*명')
 pair=re.search(r'신청\s*([0-9,]+)\s*/\s*(?:모집\s*)?([0-9,]+)\s*명',label+' '+text)
 if pair:applicants,capacity=[int(x.replace(',','')) for x in pair.groups()]
 for value in (text,label):
  a,b=recruitment_counts(value)
  if a is None:
   m=re.search(r'(?:크리에이터|신청한 리뷰어|신청자)\s*([\d,]+)\s*/\s*([\d,]+)',value)
   if m:a,b=(int(v.replace(',','')) for v in m.groups())
  if a is not None:
   applicants,capacity=a,b;break
 benefit=''
 m=re.search(r'(?:제공\s*(?:내역|혜택|내용|상품|서비스)|체험\s*혜택)\s*[:：]?\s*(.{2,180}?)(?=\s+(?:신청|모집|리뷰|미션|안내)|$)',text)
 if m:benefit=m[1].strip()
 if not benefit:
  m=re.search(r'(?:제공\s*(?:내역|혜택|내용|상품|서비스)|체험\s*혜택)\s*[:：]?\s*(.{2,180}?)(?=\s+(?:신청|모집|리뷰|미션|안내)|$)',label)
  if m:benefit=m[1].strip()
 fee=number(r'(?:원고료|현금|제작비)\s*[:：]?\s*([0-9,]+)\s*원')
 if fee is None:
  m=re.search(r'(?:원고료|현금|제작비)\s*[:：]?\s*(\d+(?:\.\d+)?)\s*만원',label+' '+benefit+' '+text)
  if m:fee=round(float(m[1])*10000)
 region='';m=re.search(r'\[([^]]+)\]',title)
 if m and re.match(r'서울|경기|인천|부산|대구|대전|광주|울산|세종|강원|충[남북]|전[남북]|경[남북]|제주|창원|청주|춘천|화성|익산',m[1]):region=m[1]
 channels=[x for x,pattern in [('블로그','블로그'),('인스타그램','인스타|릴스'),('릴스','릴스'),('클립','클립'),('유튜브','유튜브')] if re.search(pattern,label[:100]+' '+title)]
 kind=next((x for x,pattern in [('방문형','방문형'),('배송형','배송형|배송체험'),('기자단','기자단'),('구매평','구매평')] if re.search(pattern,label[:100]+' '+title)), '')
 image=up.urljoin(link,p.meta.get('og:image','')) if p.meta.get('og:image') else ''
 if not image.startswith('https://'):image=''
 return (image,capacity,applicants,benefit,fee,region,','.join(channels),kind)

def structured(p, name, base):
 """Only explicit public JSON records with a matching known campaign URL."""
 for raw in p.scripts:
  try:root=json.loads(raw)
  except (ValueError,RecursionError):continue
  stack=[root];seen=0
  while stack and seen<20000:
   node=stack.pop();seen+=1
   if isinstance(node,list):stack.extend(node[:2000]);continue
   if not isinstance(node,dict):continue
   stack.extend(v for v in node.values() if isinstance(v,(dict,list)))
   url=node.get('url') or node.get('campaignUrl')
   title=node.get('name') or node.get('title')
   end=node.get('applicationEndDate') or node.get('recruitmentEndDate')
   start=node.get('applicationStartDate') or node.get('recruitmentStartDate')
   if not all(isinstance(v,str) for v in (url,title,start,end)):continue
   try:
    link=canonical(base,url)
    if up.urlsplit(link).hostname!=up.urlsplit(base).hostname or not detail(name,link):continue
    a=dt.date.fromisoformat(start[:10]);b=dt.date.fromisoformat(end[:10])
   except (ValueError,TypeError):continue
   yield link,f'공고명: {title} 모집 {a} ~ {b}'

def enrich(name,title,label,text,extra):
 image,capacity,applicants,benefit,fee,region,channel,kind=extra
 if name=='포블로그' and not benefit:
  m=re.search(r'모집\s*[\d,]+명\s+(.+?)\s+모집\s+\d{1,2}[./]',label)
  if m:
   value=m[1].strip()
   if value.startswith(title):benefit=value[len(title):].strip()[:180]
 if not region:
  m=re.search(r'\[([^]]+)\]',title)
  if m and re.search(r'서울|경기|인천|부산|대구|대전|광주|울산|세종|강원|충[남북]|전[남북]|경[남북]|제주|청주|춘천|화성|익산|창원|천안|수원|성남|고양|김포|용인|포항|전주|거제',m[1]):region=m[1]
 if name=='클라우드리뷰':
  fields=campaign_fields(text,label)
  if fields:benefit,fee,kind=fields['benefit'],fields['fee'],fields['kind'] or kind
 elif name!='포블로그':kind=campaign_kind(label[:200]+' '+title) or kind
 points=reward_points(label+' '+benefit)
 if points is not None and not re.search(r'포인트|\d\s*[Pp]\b|[Pp]\s*\d',benefit):benefit=(benefit+' · ' if benefit else '')+f'{points:,} 포인트'
 if capacity is not None and capacity<=0:capacity=None
 if applicants is not None and applicants<0:applicants=None
 return image,capacity,applicants,benefit,fee,region,channel,kind

def promotional(title):return bool(re.search(r'파트너스\s*포스팅\s*이벤트|연말\s*결산|회원가입\s*이벤트',title))

class NoRedirect(req.HTTPRedirectHandler):
 def redirect_request(self,*args,**kwargs):return None
opener=req.build_opener(NoRedirect())
def fetch(url):
 for attempt in range(2):
  try:
   with opener.open(req.Request(url,headers={'User-Agent':AGENT}),timeout=20 if up.urlsplit(url).hostname=='www.seoulouba.co.kr' else 10) as r:return r.read(1500000).decode(r.headers.get_content_charset() or 'utf-8','replace')
  except urllib.error.HTTPError as e:
   if e.code not in (500,502,503,504) or attempt:raise
  except (TimeoutError,urllib.error.URLError):
   if attempt:raise
  time.sleep(3)

def pagination(url,href,label):
 u=up.urlsplit(url);v=up.urlsplit(canonical(url,href))
 if v.scheme!='https' or v.hostname!=u.hostname or v.path!=u.path:return None
 a=up.parse_qs(u.query);b=up.parse_qs(v.query)
 keys={'page','p','pageNo','pageNum','pageIndex','pg','offset'}
 changed={k for k in a.keys()|b.keys() if a.get(k)!=b.get(k)}
 if changed and changed<=keys and all(re.fullmatch(r'\d{1,5}',x) for k in changed for x in b.get(k,[])) and any(k in b for k in changed):return v.geturl()
 return None

def render_public(url, robots):
 # No login, challenge solving, proxy or access-control bypass.
 from playwright.sync_api import sync_playwright
 host=up.urlsplit(url).hostname
 with sync_playwright() as pw:
  browser=pw.chromium.launch(headless=True)
  try:
   context=browser.new_context(user_agent=AGENT, service_workers='block', accept_downloads=False)
   def guard(route):
    target=up.urlsplit(route.request.url)
    if target.scheme!='https' or target.hostname!=host or route.request.method!='GET' or not robots.can_fetch(AGENT,route.request.url) or route.request.resource_type in ('image','media','font'):
     route.abort()
    else:route.continue_()
   context.route('**/*',guard)
   page=context.new_page()
   response=page.goto(url,wait_until='domcontentloaded',timeout=15000)
   if response is None or response.status>=400:raise RuntimeError('browser HTTP failure')
   try:page.wait_for_selector('a[href*="campaign"], a[href*="/taste/"]',timeout=3500)
   except Exception:pass
   return parse(page.content()[:1500000])
  finally:browser.close()

class ScanNotes(list):
 def __init__(self):
  super().__init__();self.metrics=dict(root_access=False,list_access=0,candidates=0,detail_attempts=0,detail_access=0,valid=0,rejected=0,unprocessed=0,reason='미확인')

def home_scan(name,base,robots):
 notes=ScanNotes()
 rows=[]
 try:
  if not robots.can_fetch(AGENT,base):
   raise PermissionError
  time.sleep(max(2,robots.crawl_delay(AGENT) or 0))
  html=fetch(base)
  notes.metrics.update(root_access=True,list_access=1)
  dates={}
  if name in ('포포몬','레뷰'):
   if os.environ.get('COLLECT_BROWSER')!='1':
    notes.metrics['reason']='동적 공개 목록에 브라우저 필요'
    notes.append(notes.metrics['reason'])
    return rows,notes
   rules=None
   if name=='레뷰':
    api=rp.RobotFileParser()
    api.parse(fetch('https://api.weble.net/robots.txt').splitlines())
    rules=lambda url:api.can_fetch(AGENT,url)
   html,dates=platform_cards.render_home(base,AGENT,robots,rules)
  cards,total=platform_cards.cards(name,base,html,dt.datetime.now(KST).date(),dates)
  for link,card in list(cards.items())[:60]:
   title=card['title']
   if promotional(title):continue
   label=card['text']
   extra=list(metadata(title,label,'',parse(''),link))
   extra[:4]=[card[k] for k in ('image','capacity','applicants','benefit')]
   rows.append((link,title,card['deadline'],*extra))
  reason='공개 홈 목록 검증 성공' if rows else ('제목·모집 기간·인원 검증 실패' if total else '공개 홈 카드 미발견')
  notes.metrics.update(candidates=total,valid=len(rows),rejected=total-len(cards),unprocessed=max(0,len(cards)-60))
 except PermissionError:reason='공개 접근 제한'
 except TimeoutError:reason='공개 목록 응답 지연'
 except urllib.error.HTTPError as exc:reason='공개 목록 HTTP '+str(exc.code)
 notes.metrics['reason']=reason
 notes.append(reason)
 print(name,reason,notes.metrics['candidates'],len(rows),flush=True)
 return rows,notes

def scan(name,base):
 robots=rp.RobotFileParser();host=up.urlsplit(base).hostname
 try:robots.parse(fetch(up.urljoin(base,'/robots.txt')).splitlines())
 except urllib.error.HTTPError as e:
  if e.code==404:robots.parse(['User-agent: *','Disallow:'])
  else:raise
 if name in platform_cards.SITES:return home_scan(name,base,robots)
 started=time.monotonic();budget=420
 def remaining():return time.monotonic()-started<budget
 def get(url):
  if not remaining():raise TimeoutError('platform budget')
  if not robots.can_fetch(AGENT,url):raise ValueError('robots disallowed')
  time.sleep(max(2,robots.crawl_delay(AGENT) or 0));return parse(fetch(url))
 candidates={};public_cards={};errors=ScanNotes();rows=[];visited={base};queue=[];observed_links=set()
 try:root=get(base);errors.metrics['root_access']=True;errors.metrics['list_access']+=1
 except Exception as e:
  errors.append('Root:'+type(e).__name__+': '+str(e)[:120]);root=parse('')
 def discover(p,url):
  if name in ('리뷰노트','미블'):
   for link,card in extract_cards(p.raw_html,name,url,canonical,detail,dt.datetime.now(KST).date()).items():
    if robots.can_fetch(AGENT,link):
     u=up.urlsplit(link);key=up.urlunsplit((u.scheme,u.netloc,u.path.rstrip('/'),'',''));public_cards[key]=card
  for href,label in list(p.links)+list(structured(p,name,base)):
   try:link=canonical(url,href);u=up.urlsplit(link)
   except ValueError:continue
   if u.scheme=='https' and u.hostname==host and len(observed_links)<80:
    observed_links.add(u.path+('?'+'&'.join(sorted(up.parse_qs(u.query))) if u.query else ''))
   nxt=pagination(url,href,label)
   if not nxt and u.scheme=='https' and u.hostname==host and not detail(name,link) and re.search(r'체험단|캠페인|방문형|배송형|기자단|모집공고',label) and not re.search(r'로그인|회원가입|신청하기|광고주|마이페이지',label) and len(queue)<24 and link!=base:nxt=link
   if nxt and nxt not in visited and nxt not in queue:queue.append(nxt)
   if u.scheme=='https' and u.hostname==host and detail(name,link):
    if name in ('아싸뷰','서울오빠','리뷰플레이스'):
     key={'아싸뷰':'cp_id','서울오빠':'c','리뷰플레이스':'id'}[name]
     link=up.urlunsplit((u.scheme,u.netloc,u.path,key+'='+up.parse_qs(u.query)[key][0],''))
    else:link=up.urlunsplit((u.scheme,u.netloc,u.path.rstrip('/'),u.query if u.path.endswith('.php') else '',''))
    if link not in candidates or len(label)>len(candidates[link]):candidates[link]=label
 discover(root,base)
 if (not candidates or (name in ('리뷰노트','미블') and not public_cards)) and os.environ.get('COLLECT_BROWSER')=='1' and remaining() and robots.can_fetch(AGENT,base):
  try:
   discover(render_public(base,robots),base)
   errors.metrics['root_access']=True;errors.metrics['list_access']+=1
   print(name,'browser candidates',len(candidates),flush=True)
  except Exception as e:errors.append('Browser:'+type(e).__name__)
 for path in LISTS.get(name,[]):
  try:
   link=canonical(base,path);visited.add(link);before=len(candidates);discover(get(link),link);errors.metrics['list_access']+=1
   if len(candidates)==before and (not candidates or (name in ('리뷰노트','미블') and not public_cards)) and os.environ.get('COLLECT_BROWSER')=='1' and remaining() and robots.can_fetch(AGENT,link):discover(render_public(link,robots),link)
  except Exception as e:errors.append(type(e).__name__+': '+str(e)[:120])
 while queue and len(visited)<8 and remaining():
  link=queue.pop(0);visited.add(link)
  try:
   before=len(candidates);discover(get(link),link);errors.metrics['list_access']+=1
   if len(candidates)==before and (not candidates or (name in ('리뷰노트','미블') and not public_cards)) and os.environ.get('COLLECT_BROWSER')=='1' and remaining() and robots.can_fetch(AGENT,link):discover(render_public(link,robots),link)
  except Exception as e:errors.append(type(e).__name__+': '+str(e)[:120])
 errors.metrics['candidates']=len(candidates)
 print(json.dumps({'platform':name,'list_pages':len(visited),'detail_candidates':len(candidates)},ensure_ascii=False),flush=True)
 # These platforms expose campaign cards publicly, but detailed pages require login.
 # Use only the validated public card; do not request protected details.
 if name in ('리뷰노트','미블'):
  for link,card in list(public_cards.items())[:60]:
   title=card['title']
   if promotional(title):continue
   label=card['text'];extra=list(metadata(title,label,'',parse(''),link))
   extra[:4]=[card['image'],card['capacity'],card['applicants'],card['benefit']]
   rows.append((link,title[:300],card['deadline'],*enrich(name,title,label,'',extra)))
  errors.append(f'공개 목록 검증 {len(rows)}건 / 후보 {len(candidates)}건')
  if not rows:errors.append('공개 카드의 제목·마감일·신청인원 동시 검증 실패')
  examined=min(60,len(public_cards))
  errors.metrics.update(valid=len(rows),rejected=examined-len(rows),public_cards=len(public_cards),unprocessed=max(0,len(candidates)-examined),reason='공개 목록 추출 성공' if rows else '공개 목록 추출 실패')
  return rows,errors
 browser_details=0
 for link,label in sorted(candidates.items(),key=lambda item: not bool(deadline(item[1])))[:60]:
  if not remaining():errors.append("TimeBudget");break
  try:
   errors.metrics['detail_attempts']+=1
   p=get(link);text=' '.join(p.text);d=detail_deadline(name,text,label)
   if not d and os.environ.get('COLLECT_BROWSER')=='1' and name!='포블로그' and remaining() and browser_details<12:
    browser_details+=1
    p=render_public(link,robots);text=' '.join(p.text);d=detail_deadline(name,text,label)
   if text.strip():errors.metrics['detail_access']+=1
   title=campaign_title(name,p,label)
   if promotional(title):continue
   if not title:
    m=re.search(r'공고명: (.+?) 모집 \d{4}-',label)
    if m and not promotional(m[1]):title=m[1]
   if d and title:
    extra=metadata(title,label,text.split('리뷰 작성시')[0] if name=='클라우드리뷰' else text,p,link)
    rows.append((link,title[:300],d,*enrich(name,title,label,text,extra)))
   print(json.dumps({'platform':name,'url':link,'title':title[:100],'deadline':d,'card':label[:500],'detail_header':text.split('캠페인 정보')[0][:500] if name=='클라우드리뷰' else '', 'counts_present':bool(recruitment_counts(text)[0] is not None)},ensure_ascii=False),flush=True)
  except Exception as e:errors.append(type(e).__name__+': '+str(e)[:120]);print(name,link,type(e).__name__,flush=True)
 errors.append(f'탐색 {len(visited)}페이지 / 후보 {len(candidates)}건 / 검증 {len(rows)}건')
 if not candidates:
  errors.append('공고 링크 미발견')
  print(json.dumps({'platform':name,'observed_public_paths':sorted(observed_links)},ensure_ascii=False),flush=True)
 elif not rows:errors.append('모집 기간 또는 제목 검증 불충족')
 reason='공고 추출 성공' if rows else ('제목 또는 모집일 검증 실패' if candidates else '공고 링크 미발견')
 if not rows and any('robots disallowed' in e or '403' in e or '401' in e for e in errors):reason='공개 접근 제한'
 errors.metrics.update(valid=len(rows),rejected=max(0,errors.metrics['detail_attempts']-len(rows)),unprocessed=max(0,len(candidates)-errors.metrics['detail_attempts']),reason=reason)
 return rows,errors

def collect():
 if not os.environ.get('DATABASE_URL'):raise RuntimeError('DATABASE_URL required')
 from app import db
 def run(item):
  name,base=item
  now=dt.datetime.now(dt.timezone.utc).isoformat();rows=[];started=time.monotonic();report={}
  try:
   rows,errors=scan(name,base);report=getattr(errors,'metrics',{}).copy();status='수집 성공' if rows else '공개 HTML 진단 완료 · 공고 미확인';status+=(' · '+', '.join(dict.fromkeys(errors))[:250]) if errors else ''
  except Exception as e:
   status='수집 보류: '+type(e).__name__+(f' HTTP {e.code}' if isinstance(e,urllib.error.HTTPError) else '')
   report={'reason':status,'valid':0}
  return name,now,rows,status,round(time.monotonic()-started),report
 with ThreadPoolExecutor(max_workers=3) as pool:
  selected=os.environ.get('COLLECT_SOURCE','').strip()
  if selected and selected not in SOURCES:raise ValueError('unknown source')
  with db() as c:disabled={r['source'] for r in c.execute('SELECT source FROM collection_settings WHERE enabled=0').fetchall()}
  results=list(pool.map(run,[(k,v) for k,v in SOURCES.items() if k not in disabled and (not selected or k==selected)]))
 for name,now,rows,status,seconds,report in results:
  with db() as c:
   rows,report=save_collection(c,name,now,rows,status,seconds,report)
  print(name,len(rows),status,flush=True)
  print(json.dumps({'platform':name,'saved':len(rows),'with_image':sum(bool(r[3]) for r in rows),'with_counts':sum(r[4] is not None and r[5] is not None for r in rows),'with_benefit':sum(bool(r[6]) for r in rows),'with_fee':sum(r[7] is not None for r in rows),'with_region':sum(bool(r[8]) for r in rows)},ensure_ascii=False),flush=True)
def diagnose():
 # Read-only live diagnostic; optional isolated test storage only.
 def check(item):
  name,base=item
  try:
   rows,errors=scan(name,base)
   return {'platform':name,'valid_rows':len(rows),'metrics':getattr(errors,'metrics',{}),'diagnostics':errors,'samples':[{'url':r[0],'title':r[1],'deadline':r[2],'capacity':r[4],'applicants':r[5],'benefit':r[6],'fee':r[7],'region':r[8],'channel':r[9],'kind':r[10]} for r in rows[:5]],'quality':{'counts':sum(r[4] is not None and r[5] is not None for r in rows),'benefit':sum(bool(r[6]) for r in rows),'image':sum(bool(r[3]) for r in rows)}},rows
  except Exception as exc:
   return {'platform':name,'valid_rows':0,'diagnostics':[type(exc).__name__+': '+str(exc)[:300]],'samples':[]},[]
 with ThreadPoolExecutor(max_workers=3) as pool:
  selected=os.environ.get('COLLECT_DIAGNOSTIC_SOURCES','').strip()
  names=[n.strip() for n in selected.split(',') if n.strip()] if selected else list(SOURCES)
  if set(names)-SOURCES.keys():raise ValueError('unknown diagnostic source')
  checked=list(pool.map(check,[(n,SOURCES[n]) for n in dict.fromkeys(names)]))
 results=[];failed=False
 for report,rows in checked:
  if os.environ.get('COLLECT_DIAGNOSTIC_STORE')=='1':
   try:
    from collection_store import validate_test_storage
    report['test_storage']=validate_test_storage(report['platform'],rows)
   except Exception as exc:
    report['test_storage']={'status':'failed','reason':type(exc).__name__+': '+str(exc)[:300]};failed=True
  results.append(report)
 with open('collection-diagnostics.json','w',encoding='utf-8') as f:json.dump(results,f,ensure_ascii=False,indent=2)
 print(json.dumps(results,ensure_ascii=False,indent=2),flush=True)
 if failed:raise SystemExit(1)
if __name__=='__main__':
 if os.environ.get('COLLECT_DIAGNOSTIC')=='1':diagnose()
 else:collect()
