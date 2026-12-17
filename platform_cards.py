"""Only public home cards. Detail URLs are user links, never crawler targets."""
from datetime import date
import re
from urllib.parse import urlsplit, parse_qs, urljoin
from campaign_normalize import relative_deadline, recruitment_counts
from public_cards import CardTree, COUNT, DATE, CLOSED

SITES = ('리뷰플레이스', '서울오빠', '포포몬', '레뷰')
REVU_HOST = 'api.weble.net'
REVU_PATHS = {'/v1/campaigns/'+x for x in ('trending','deadline','high-selection','premier')}
POPOMON_PATH = '/api_p/main/fetch_getMainContent'


def allowed_request(host, request, robots, api_rules):
    u = urlsplit(request.url)
    if u.scheme != 'https' or request.resource_type in ('image','font','media'):
        return False
    if u.netloc == REVU_HOST and host == 'www.revu.net':
        return bool(api_rules and request.method == 'GET' and request.resource_type in ('xhr','fetch')
                    and u.path in REVU_PATHS and api_rules(request.url))
    if u.netloc != host or not robots(request.url):
        return False
    if request.method == 'POST':
        return (host == 'popomon.com' and u.path == POPOMON_PATH and not u.query
                and request.resource_type == 'xhr')
    return request.method == 'GET' and not u.path.startswith(('/next/api/auth/', '/api_p/'))


def revu_dates(items):
    dates = {}
    for item in items:
        if not isinstance(item,dict) or item.get('active') is not True:
            continue
        try:
            end = date.fromisoformat(item['requestEndedOn'])
        except (ValueError,TypeError,KeyError):
            continue
        dates[str(item.get('id'))] = end
    return dates


def render_home(base, agent, robots, api_rules):
    from playwright.sync_api import sync_playwright, TimeoutError as BrowserTimeout
    host = urlsplit(base).hostname
    dates = {}
    def guard(route):
        if allowed_request(host,route.request,lambda url: robots.can_fetch(agent,url),api_rules):
            route.continue_()
        else:
            route.abort()

    def capture(response):
        u = urlsplit(response.url)
        if u.netloc == REVU_HOST and u.path in REVU_PATHS and response.status == 200:
            try:
                dates.update(revu_dates(response.json()['items']))
            except (ValueError,KeyError,TypeError):
                pass

    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True)
        try:
            ctx = browser.new_context(user_agent=agent,service_workers='block',accept_downloads=False)
            ctx.route('**/*',guard)
            page = ctx.new_page()
            page.on('response',capture)
            response = page.goto(base,wait_until='domcontentloaded',timeout=30000)
            if response is None or response.status >= 400:
                raise RuntimeError('public home unavailable')
            selector = 'a[href^="/campaign/"]' if host=='www.revu.net' else '[id^="customCampListLOGS"] h3'
            page.wait_for_selector(selector,state='attached',timeout=25000)
            # Sections hydrate independently. Keep verified cards on a slow response.
            try:
                page.wait_for_function("""selector => document.querySelectorAll(selector).length >= 40""",
                                       arg=selector,timeout=8000)
            except BrowserTimeout:
                pass
            page.wait_for_timeout(750)
            return page.content()[:2000000], dates
        except BrowserTimeout as exc:
            raise TimeoutError('public list timeout') from exc
        finally:
            browser.close()


def identity(node,name,base):
    if name=='포포몬':
        match=re.fullmatch(r'customCampListLOGS([0-9]+)',node.attrs.get('id') or '')
        if match:
            return base+'next/campaign/'+match[1],match[1]
        return
    if node.tag!='a' or not node.attrs.get('href'):
        return
    try:
        u=urlsplit(urljoin(base,node.attrs['href']))
    except ValueError:
        return
    if u.scheme!='https' or u.netloc!=urlsplit(base).netloc:
        return
    if name=='레뷰':
        m=re.fullmatch('/campaign/([0-9]+)/?',u.path)
        if m:
            return base+'campaign/'+m[1],m[1]
        return
    path,key=('/pr','id') if name=='리뷰플레이스' else ('/campaign','c')
    ids=parse_qs(u.query).get(key,[])
    if u.path.rstrip('/')==path and len(ids)==1 and re.fullmatch('[0-9]+',ids[0]):
        return base+path[1:]+'/?'+key+'='+ids[0],ids[0]


def cards(name,base,html,today,dates):
    tree=CardTree()
    tree.feed(html)
    found=set()
    results={}
    for node in tree.root.nodes():
        pair=identity(node,name,base)
        if not pair:
            continue
        link,ident=pair
        found.add(link)
        parts=node.parts()
        text=' '.join(parts)
        counts=COUNT.findall(text)
        if len(counts)!=1 or CLOSED.search(text):
            continue
        if not re.fullmatch(r'신청\s*(?:\d+|\d{1,3}(?:,\d{3})+)\s*명?\s*/\s*(?:모집\s*)?(?:\d+|\d{1,3}(?:,\d{3})+)\s*명?', counts[0]) or len(counts[0])>60:
            continue
        applicants,capacity=recruitment_counts(counts[0])
        if applicants is None or not capacity or max(capacity,applicants)>2147483647:
            continue
        nodes=list(node.nodes())
        def field(cls):
            return next((' '.join(n.parts()) for n in nodes if cls in (n.attrs.get('class') or '').split()),'')
        if name=='레뷰':
            title,benefit=field('card-title'),field('card-desc')
            end=dates.get(ident)
            if not end or end<today:
                continue
            deadline=end.isoformat()
        else:
            labels=DATE.findall(field('date') if name=='리뷰플레이스' else text)
            if len(labels)!=1 or re.search(r'선정\s*D\s*-',text):
                continue
            deadline=relative_deadline(labels[0],today)
            if name=='리뷰플레이스':
                title,benefit=field('tit'),field('txt')
            elif name=='포포몬':
                title=next((' '.join(n.parts()) for n in nodes if n.tag=='h3'),'')
                benefit=next((parts[i+1] for i,x in enumerate(parts[:-1]) if DATE.fullmatch(x) and not parts[i+1].startswith('신청')),'')
            else:
                title=next((x for x in parts if x.startswith('[') and ']' in x),'')
                benefit=''
        if not deadline or not 2<=len(title)<=180 or DATE.search(title) or COUNT.search(title):
            continue
        image=next((n.attrs['src'] for n in nodes if n.tag=='img' and (n.attrs.get('src') or '').startswith('https://') and 'icon' not in n.attrs['src']),'')
        results[link]=dict(title=title,deadline=deadline,applicants=applicants,capacity=capacity,
                           benefit=benefit[:180],text=text,image=image)
    return results,len(found)
