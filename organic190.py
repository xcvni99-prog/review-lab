"""Read-only projection of public campaigns and editorial search pages."""
from collections import defaultdict, Counter
import ads195
from datetime import date, timedelta, datetime
from hashlib import sha256
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from xml.etree import ElementTree as ET
from functools import lru_cache
import csv
import io
import json
import re
from flask import Response, abort, redirect, request
import growth153 as growth
import v05_store as s
import v131_store as external
from v12_regions import REGIONS
from articles190 import SEEDS

BASE=growth.BASE
ENGINES={'naver':'naver-site-verification','google':'google-site-verification','bing':'msvalidate.01'}
AREAS=dict(zip('서울 경기 인천 부산 대구 대전 광주 울산 세종 강원 충북 충남 전북 전남 경북 경남 제주'.split(),
               'seoul gyeonggi incheon busan daegu daejeon gwangju ulsan sejong gangwon chungbuk chungnam jeonbuk jeonnam gyeongbuk gyeongnam jeju'.split()))
TOPICS={'food':'맛집|식당|레스토랑','cafe':'카페|커피|디저트','beauty':'뷰티|화장품|미용','fashion':'패션|의류','home':'생활용품|생활|주방',
        'grocery':'식품|간식|밀키트','health':'건강|운동|헬스','travel':'여행|관광','stay':'숙박|펜션|호텔|리조트',
        'culture':'문화·여가|문화|전시|공연','it':'디지털·IT|IT·테크|디지털|가전','kids':'육아|유아','pet':'반려동물|강아지|고양이','finance':'경제·재테크','other':'기타'}
CHANNELS={'blog':'네이버 블로그|블로그','instagram':'인스타그램|인스타|릴스','youtube':'유튜브|쇼츠','clip':'네이버 클립|클립','tiktok':'틱톡','threads':'스레드','reels':'릴스','shorts':'쇼츠'}
KINDS={'delivery':'배송형|배송|제품','visit':'방문형|방문','press':'기자단','content':'콘텐츠 제작|서포터즈','online':'온라인','review':'구매평','remote':'재택','long':'장기체험','group':'공동체험'}
PAGES={'/campaigns':'전체 체험단 모집','/campaigns/new':'최근 7일 신규 체험단','/campaigns/closing':'마감 임박 체험단',
       '/campaigns/active':'모집 기간이 확인된 체험단'}
for group,options in [('region',{v:k for k,v in AREAS.items()}),('category',TOPICS),('type',KINDS),('channel',CHANNELS)]:
    for slug,label in options.items():PAGES['/campaigns/'+group+'/'+slug]=label.split('|')[0]+' 체험단'
PUBLIC={'/research':('체험단 정보 연구소','블로그 체험단 신청부터 후기 작성, 리뷰어 모집과 성과 분석까지 단계별로 살펴보세요.'),
        '/bloggers':('블로거 커뮤니티와 서로이웃 추가','리뷰어 전용 커뮤니티에서 블로그 서로이웃을 만나고 SNS 운영 정보를 공유하는 방법입니다.'),
        '/brands/guide':('광고주 체험단 모집과 블로그 광고 안내','무료 공고 작성, 리뷰어 선택, 체험단 광고 비용 및 정기 모집 방법을 알아보세요.')}
def migrate(c):
    for spec in [
        "v190_verify(engine TEXT PRIMARY KEY, token TEXT, filename TEXT, body TEXT)",
        "v190_hidden(path TEXT PRIMARY KEY)",
        "v190_article(slug TEXT PRIMARY KEY,title TEXT,body TEXT,topic TEXT,tags TEXT,headline TEXT,summary TEXT,image TEXT,related TEXT,listing TEXT,state TEXT,publish TEXT,updated TEXT)",
        "v190_metric(engine TEXT,period TEXT,path TEXT,keyword TEXT,views BIGINT,clicks BIGINT,position REAL,PRIMARY KEY(engine,period,path,keyword))"]:
        c.execute('CREATE TABLE IF NOT EXISTS '+spec)
    for slug,title,topic,body,listing in SEEDS:
        c.execute("""INSERT INTO v190_article VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(slug) DO NOTHING""",
                  (slug,title,body,topic,topic,'','','','',listing,'public','',s.today()))

def stamp():
    return s.stamp()[:16]

def live_articles(c):
    return [dict(r) for r in c.execute("""SELECT * FROM v190_article WHERE state='public' OR
             (state='scheduled' AND publish<=?) ORDER BY updated DESC,slug""",(stamp(),)).fetchall()]

def iso(value):
    try:return date.fromisoformat(str(value)[:10]).isoformat()
    except ValueError:return ''

def clean_url(url):
    if not external.safe_url(url):return ''
    p=urlsplit(url)
    args=sorted((k,v) for k,v in parse_qsl(p.query,keep_blank_values=True)
                if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid'))
    return urlunsplit(('https',p.netloc.lower(),p.path.rstrip('/') or '/',urlencode(args),''))

def classify(r):
    area=(r.get('region') or '').strip(' []')
    for long,short in [('충청남','충남'),('충청북','충북'),('경상남','경남'),('경상북','경북'),('전라북','전북'),('전라남','전남')]:
        if area.startswith(long):area=short+area[len(long):]
    if not area or area=='전국':
        match=re.match(r'^\[([^\]]{2,30})\]',r['title'])
        if match:area=match.group(1)
    if area.startswith('광주시 ') and '경기' in area:area='경기 '+area
    title=r['title']
    text=r.get('category') or title
    tags=[]
    for label,slug in AREAS.items():
        if not area.startswith(label) and not (label=='인천' and area.startswith('송도')):continue
        path='/campaigns/region/'+slug
        tags.append((path,label))
        for district in REGIONS.get(label,[])+(['송도'] if label=='인천' else []):
            if district in area:
                key='songdo' if district=='송도' else sha256(district.encode()).hexdigest()[:10]
                tags.append((path+'/'+key,label+' '+district))
        break
    for group,options,value in [('category',TOPICS,text),('type',KINDS,r.get('kind') or title),('channel',CHANNELS,r.get('channel') or title)]:
        for slug,words in options.items():
            if any(w in value for w in words.split('|')):
                tags.append(('/campaigns/'+group+'/'+slug,words.split('|')[0]))
    return tags

@lru_cache(maxsize=8192)
def classified(region,title,category,kind,channel):
    return classify(dict(region=region,title=title,category=category,kind=kind,channel=channel))

def catalog(c):
    today=s.today()
    query,args=external.active_query(date.fromisoformat(today))
    items={}
    aliases={}
    seen={}
    groups=defaultdict(list)
    labels=PAGES.copy()
    hidden={r['path'] for r in c.execute('SELECT path FROM v190_hidden').fetchall()}
    direct=c.execute("""SELECT a.id,a.title,a.channel,a.region,a.category,a.capacity,a.created,m.opens,m.closes AS deadline,m.benefit,
              d.kind,d.channels,(SELECT MAX(recorded) FROM v173_terms t WHERE t.cid=a.id AND t.reviewer=0) AS modified
              FROM campaigns a LEFT JOIN v05_campaigns m ON m.cid=a.id LEFT JOIN v170_details d ON d.cid=a.id
              WHERE m.cid IS NULL OR (m.status='open' AND m.opens<=? AND m.closes>=?) ORDER BY a.id DESC""",(today,today)).fetchall()
    for raw in direct:
        r=dict(raw)
        path='/campaign/'+str(r['id'])
        r.update(closes=r['deadline'],path=path,source='체험단 설계소',channel=r['channels'] or r['channel'],first_seen=iso(r['created']),changed=iso(r['modified'] or r['created']))
        items[path]=r
    query=query.replace('SELECT * FROM','SELECT source,url,title,first_seen,last_seen,deadline,benefit,channel,kind,fee,region,applicants,capacity FROM',1)
    for raw in c.execute(query+' ORDER BY last_seen DESC,url',args).fetchall():
        r=dict(raw)
        link=clean_url(r['url'])
        if not link or not iso(r['deadline']) or not r['title'].strip():continue
        path='/campaigns/item/'+sha256(link.encode()).hexdigest()[:24]
        key=(r['source'],re.sub(r'\s+','',r['title']).casefold(),r['deadline'],r['region'],r['channel'],r['benefit'])
        if path in items:
            aliases[r['url']]=path
            continue
        if key in seen:
            aliases[path]=seen[key]
            continue
        seen[key]=path
        r.update(path=path,changed=iso(r['last_seen']),opens='')
        items[path]=r
    recent=(date.fromisoformat(today)-timedelta(days=6)).isoformat()
    soon=(date.fromisoformat(today)+timedelta(days=3)).isoformat()
    for r in sorted(items.values(),key=lambda a:str(a['first_seen']),reverse=True):
        tags=classified(r.get('region'),r['title'],r.get('category'),r.get('kind'),r.get('channel'))
        r['labels']=[label for path,label in tags if '/category/' in path]
        if r['path'] in hidden:continue
        groups['/campaigns'].append(r)
        if r['deadline']:groups['/campaigns/active'].append(r)
        if recent<=iso(r['first_seen'])<=today:groups['/campaigns/new'].append(r)
        if r['deadline'] and r['deadline']<=soon:groups['/campaigns/closing'].append(r)
        for path,label in tags:
            labels.setdefault(path,label+' 체험단')
            groups[path].append(r)
    groups['/campaigns/closing'].sort(key=lambda r:r['deadline'])
    return items,groups,labels,hidden,aliases

def indexable(groups,path,hidden):
    if path in hidden:return False
    return len(groups.get(path,[]))>=(5 if path.count('/')==4 else 1 if path=='/campaigns' else 3)

def group_meta(label,path,rows):
    return growth.metadata(path,label,f'{label} {len(rows)}건의 모집 마감일, 제공 혜택, 지역과 신청 채널을 출처별로 비교하세요.')

def item_meta(r):
    text=' · '.join(str(v) for v in [r['source'],r['region'],r['kind'],r['channel'],r['deadline']+' 마감',r['benefit']] if v)
    return growth.metadata(r['path'],r['title']+' · '+r['source'],text)

def article_meta(a):
    meta=growth.metadata('/research/'+a['slug'],a['headline'] or a['title'],a['summary'] or a['body'])
    if a['image']:meta['image']=a['image']
    return meta

def inventory(c,cat):
    items,groups,labels,hidden,aliases=cat
    out={path:(growth.metadata(path,*v),'') for path,v in PUBLIC.items()}
    for a in live_articles(c):
        out['/research/'+a['slug']]=(article_meta(a),max(a['updated'],a['publish'][:10]))
    for path,rows in groups.items():
        if indexable(groups,path,hidden):
            out[path]=(group_meta(labels[path],path,rows),max((r['changed'] for r in rows),default=''))
    for path,r in items.items():
        if path in hidden:continue
        if 'url' in r:
            if not (r['labels'] or r['channel'] or r['region'] or r['benefit'] or r['kind']):continue
            meta=item_meta(r)
        else:meta=growth.campaign_meta(r,r)
        out[path]=(meta,r['changed'])
    return out

@lru_cache(maxsize=3)
def xml(entries):
    root=ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
    for path,modified in entries:
        node=ET.SubElement(root,'url')
        ET.SubElement(node,'loc').text=BASE+path
        if modified:ET.SubElement(node,'lastmod').text=modified
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)

def sitemap(c,part=None):
    entries={'/':'','/direct':''}
    entries.update({v:'' for group in growth.facets(c).values() for v in group.values()})
    entries.update({k:v[1] for k,v in inventory(c,catalog(c)).items()})
    chunks=(len(entries)+44999)//45000
    if part is not None:
        if not 1<=part<=chunks:abort(404)
        data=xml(tuple(entries.items())[(part-1)*45000:part*45000])
    elif chunks>1:
        root=ET.Element('sitemapindex',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
        for n in range(1,chunks+1):
            ET.SubElement(ET.SubElement(root,'sitemap'),'loc').text=BASE+f'/sitemap-{n}.xml'
        data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    else:data=xml(tuple(entries.items()))
    response=Response(data,mimetype='application/xml')
    response.cache_control.no_cache=True
    response.set_etag(sha256(data).hexdigest())
    return response.make_conditional(request)

def verification(c):
    return {r['engine']:dict(r) for r in c.execute('SELECT * FROM v190_verify').fetchall()}

def context(c):
    return {ENGINES[k]:v['token'] for k,v in verification(c).items() if v['token']}

def verify_save(c,f):
    engine=f['engine']
    if engine not in ENGINES:abort(400)
    token=f.get('token_value','').strip()
    filename=f.get('filename','').strip()
    body=f.get('file_body','').strip()
    if token and not re.fullmatch('[a-zA-Z0-9_-]{6,200}',token):abort(400)
    if filename or body:
        if engine=='bing':
            if filename!='BingSiteAuth.xml' or not re.fullmatch(r'(?:<\?xml [^<>]{1,90}\?>\s*)?<users>\s*<user>[\w-]{6,128}</user>\s*</users>',body):abort(400)
        elif not re.fullmatch(engine+r'[a-zA-Z0-9_-]{5,128}\.html',filename) or body!=engine+'-site-verification: '+filename:abort(400)
    c.execute("""INSERT INTO v190_verify VALUES(?,?,?,?) ON CONFLICT(engine) DO UPDATE SET
        token=excluded.token,filename=excluded.filename,body=excluded.body""",(engine,token,filename,body))

def report(c,f):
    engine=f['engine']
    if engine not in ENGINES:abort(400)
    period=iso(f['day'])
    if not period or period>s.today():abort(400)
    data=request.files['csv'].stream.read(1000001)
    if len(data)>1000000:abort(400)
    import math
    try:
        rows=csv.DictReader(io.StringIO(data.decode('utf-8-sig')),strict=True)
        if rows.fieldnames!=['path','query','impressions','clicks','position']:abort(400)
        count=0
        for row in rows:
            path=row['path'].removeprefix(BASE)
            query=row['query'].strip()
            views=int(row['impressions'])
            clicks=int(row['clicks'])
            pos=float(row['position']) if row['position'] else None
            if not path.startswith('/') or len(path)>400 or len(query)>200 or not 0<=clicks<=views<=10**12 or (pos is not None and (not math.isfinite(pos) or not 0<pos<1000000)):abort(400)
            c.execute("""INSERT INTO v190_metric VALUES(?,?,?,?,?,?,?) ON CONFLICT(engine,period,path,keyword)
                DO UPDATE SET views=excluded.views,clicks=excluded.clicks,position=excluded.position""",(engine,period,path,query,views,clicks,pos))
            count+=1
        if not count:abort(400)
    except (ValueError,AttributeError,csv.Error,TypeError):abort(400)

def editor(c,f):
    slug=f['slug'].strip()
    if not re.fullmatch('[a-z0-9][a-z0-9-]{1,79}',slug):abort(400)
    state=f['state']
    if state!='deleted' and f.get('original','') and f['original']!=slug:abort(400)
    if state=='deleted':
        c.execute("UPDATE v190_article SET state='deleted' WHERE slug=?",(slug,))
        return
    if state not in ('public','draft','private','scheduled'):abort(400)
    data={k:f.get(k,'').strip() for k in ('title','body','topic','tags','headline','summary','image','related','listing','publish')}
    if not data['title'] or not data['body'] or any(len(v)>(30000 if k=='body' else 1000 if k=='image' else 240) for k,v in data.items()):abort(400)
    if data['image'] and not external.safe_url(data['image']):abort(400)
    if data['listing'] and not re.fullmatch(r'/campaigns(?:/[a-z0-9-]+){0,3}|/campaign/[0-9]+',data['listing']):abort(400)
    if state=='scheduled':
        try:data['publish']=datetime.strptime(data['publish'],'%Y-%m-%dT%H:%M').isoformat(timespec='minutes')
        except ValueError:abort(400)
    else:data['publish']=''
    c.execute("""INSERT INTO v190_article VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(slug) DO UPDATE SET
        title=excluded.title,body=excluded.body,topic=excluded.topic,tags=excluded.tags,headline=excluded.headline,
        summary=excluded.summary,image=excluded.image,related=excluded.related,listing=excluded.listing,
        state=excluded.state,publish=excluded.publish,updated=excluded.updated""",
        (slug,*[data[k] for k in list(data)[:-1]],state,data['publish'],s.today()))

def install(app,db,page,require,admin_allowed,user):
    def admin():
        if not admin_allowed(require()):abort(403)

    @app.after_request
    def robots190(response):
        if response.mimetype=='text/html' and not response.direct_passthrough and (response.status_code>=400 or b'name="robots" content="noindex' in response.data):
            response.headers['X-Robots-Tag']='noindex, follow'
        if request.path.startswith('/admin/'):response.headers['Cache-Control']='private, no-store'
        return response

    @app.errorhandler(404)
    def missing190(e):
        return page('<section><h1>페이지를 찾을 수 없습니다</h1><a href="/campaigns">모집 중인 체험단 찾기</a></section>',seo153=None),404

    @app.get('/<name>.html')
    @app.get('/BingSiteAuth.xml',defaults={'name':'bingxml'})
    def file190(name):
        bing=request.path=='/BingSiteAuth.xml'
        with db() as c:r=s.one(c,"SELECT body FROM v190_verify WHERE filename=?",(request.path[1:],))
        if not r:abort(404)
        return Response(r['body'],mimetype='application/xml' if bing else 'text/html',headers={'X-Content-Type-Options':'nosniff','Cache-Control':'no-store'})

    def render(kind,meta,**kw):
        ads=[]
        if not kw.get('preview') and kind!='item':
            with db() as c:ads=ads195.contextual(c)
        return page('{% include "organic190.html" %}',ads=ads,mode190=kind,seo153=meta,**kw)

    @app.get('/sitemap-<int:part>.xml')
    def sitemap190(part):
        with db() as c:return sitemap(c,part)

    @app.get('/campaigns')
    @app.get('/campaigns/<path:facet>')
    def directory190(facet=''):
        path=request.path
        with db() as c:items,groups,labels,hidden,aliases=catalog(c)
        if path in aliases:return redirect(aliases[path],301)
        if path in items:
            r=items[path]
            if path in hidden:abort(404)
            similar=[x for x in items.values() if x['path']!=path and x['path'] not in hidden and any(x.get(k) and x[k]==r[k] for k in ('region','kind','channel'))][:4]
            return render('item',item_meta(r) if (r['labels'] or r['channel'] or r['benefit'] or r['region'] or r['kind']) else None,r=r,rows=similar)
        if path not in labels:abort(404)
        rows=groups.get(path,[])
        links=[(k,labels[k],len(v)) for k,v in groups.items() if k!=path and indexable(groups,k,hidden)]
        start=max(0,min(10000,request.args.get('page',1,type=int)-1))*24
        if start and start>=len(rows):abort(404)
        meta=group_meta(labels[path],path,rows) if indexable(groups,path,hidden) and not start else None
        return render('group',meta,label=labels[path],count=len(rows),links=sorted(links),rows=rows[start:start+24],start=start)

    @app.get('/research')
    @app.get('/bloggers')
    @app.get('/brands/guide')
    @app.get('/research/<slug>')
    @app.get('/admin/seo/preview/<slug>')
    def research190(slug=None):
        preview=request.path.startswith('/admin/')
        if preview:admin()
        with db() as c:
            articles=live_articles(c)
            if not slug:
                return render('hub',growth.metadata(request.path,*PUBLIC[request.path]),articles=articles,label=PUBLIC[request.path][0])
            a=next((r for r in articles if r['slug']==slug),None)
            if preview:
                a=s.one(c,"SELECT * FROM v190_article WHERE slug=? AND state<>'deleted'",(slug,))
            if not a:abort(404)
            a=dict(a)
            items,groups,labels,hidden,aliases=catalog(c)
            path=a['listing']
            rows=[items[path]] if path in items and path not in hidden else groups.get(path,[])[:4]
            related=[x for x in articles if x['slug']!=slug]
            related.sort(key=lambda x:(x['slug'] not in a['related'].replace(' ','').split(','),x['topic']!=a['topic']))
        return render('article',None if preview else article_meta(a),article=a,articles=related[:3],rows=rows,preview=preview)

    @app.route('/admin/seo',methods=['GET','POST'])
    def admin190():
        account=user()
        if not admin_allowed(account):
            if request.method!='GET':abort(403)
            return page('''<section class="v12-auth"><h1>SEO 관리센터</h1>
                {% if signed_in %}
                <p>현재 계정에는 관리자 권한이 없습니다. 계정 이름 옆에 ADMIN 표시가 있는 계정으로 로그인해 주세요.</p>
                {% else %}
                <p>관리자 로그인이 필요합니다. 다른 브라우저에서 로그인했다면 이 창에서도 로그인해 주세요.</p>
                {% endif %}
                <a class="btn" href="/login?next=/admin/seo">{{"다른 계정으로 로그인" if signed_in else "관리자 계정으로 로그인"}}</a>
                <p>로그인 후 이 관리센터로 돌아옵니다.</p></section>''',signed_in=bool(account)),403
        with db() as c:
            if request.method=='POST':
                f=request.form
                if f['op']=='verify':verify_save(c,f)
                elif f['op']=='article':editor(c,f)
                elif f['op']=='import':report(c,f)
                elif f['op']=='toggle':
                    path=f['path']
                    if not re.fullmatch(r'/campaigns(?:/[a-z0-9-]+){0,3}',path):abort(400)
                    if f.get('hide'):c.execute("INSERT INTO v190_hidden VALUES(?) ON CONFLICT(path) DO NOTHING",(path,))
                    else:c.execute("DELETE FROM v190_hidden WHERE path=?",(path,))
                else:abort(400)
                return redirect('/admin/seo')
            cat=catalog(c)
            items,groups,labels,hidden,aliases=cat
            urls=inventory(c,cat)
            articles=[dict(r) for r in c.execute("SELECT * FROM v190_article WHERE state<>'deleted' ORDER BY updated DESC").fetchall()]
            active={a['slug'] for a in live_articles(c)}
            editing=next((a for a in articles if a['slug']==request.args.get('edit')),{})
            issues=[]
            for key in ('title','description','url'):
                values=Counter(m[key] for m,d in urls.values())
                for path,(meta,_) in urls.items():
                    if not meta[key] or values[meta[key]]>1 or (key=='url' and meta[key]!=BASE+path):issues.append(path+' · '+key+' 누락·중복 또는 주소 불일치')
            for a in articles:
                if a['listing'] and a['listing'] not in groups and a['listing'] not in items:issues.append(a['slug']+' · 연결 공고 없음')
                for k in a['related'].split(','):
                    if k.strip() and k.strip() not in active:issues.append(a['slug']+' · 관련 글 미공개 '+k.strip())
            metrics={}
            for col in ('engine','keyword','path'):
                metrics[col]=c.execute(f"""SELECT {col} AS label,SUM(views) AS views,SUM(clicks) AS clicks,
                    SUM(position*views)/NULLIF(SUM(CASE WHEN position IS NOT NULL THEN views ELSE 0 END),0) AS pos
                    FROM v190_metric GROUP BY {col} ORDER BY SUM(clicks) DESC LIMIT 30""").fetchall()
            retired=s.count(c,'SELECT COUNT(*) AS n FROM external_campaigns WHERE hidden=1 OR deadline<?',(s.today(),))
            tokens=verification(c)
        return page('{% include "admin190.html" %}',seo153=None,engines=ENGINES,tokens=tokens,articles=articles,editing=editing,
                    metrics=metrics,issues=issues,urls=urls,labels=labels,groups=groups,hidden=hidden,aliases=aliases,retired=retired,active=active)
