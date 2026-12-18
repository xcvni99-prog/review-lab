"""Campaign reporting and discoverability for public direct listings."""
from datetime import date, timedelta
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from flask import Response, abort, redirect, render_template, request
import v05_store as store
import v05_policy as policy

BASE = 'https://review-lab.onrender.com'
SOURCES = {'home':'홈','direct':'직접 모집','external':'통합검색','share':'공유 링크',
           'qr':'QR코드','saved':'관심 공고','other':'기타·직접 방문'}
LIVE = """ FROM campaigns a LEFT JOIN v05_campaigns m ON m.cid=a.id
           WHERE m.cid IS NULL OR (m.status='open' AND m.opens<=? AND m.closes>=?)"""


def migrate(c):
    c.execute("""CREATE TABLE IF NOT EXISTS v152_views (
        cid BIGINT NOT NULL, source TEXT NOT NULL, views BIGINT NOT NULL,
        started TEXT NOT NULL, PRIMARY KEY(cid,source))""")
    c.execute("""CREATE TABLE IF NOT EXISTS v152_saved (
        cid BIGINT NOT NULL, reviewer BIGINT NOT NULL, PRIMARY KEY(cid,reviewer))""")


def owned_stats(c, cid, uid):
    r = store.one(c,'SELECT * FROM campaigns WHERE id=? AND owner=?',(cid,uid))
    if not r:
        abort(404)
    m = store.one(c,'SELECT * FROM v05_campaigns WHERE cid=?',(cid,))
    visits = c.execute('SELECT * FROM v152_views WHERE cid=? ORDER BY views DESC,source',(cid,)).fetchall()
    total = sum(v['views'] for v in visits)
    start = min((v['started'] for v in visits),default=None)
    counts = {a['status']:a['n'] for a in c.execute(
        """SELECT status,COUNT(*) AS n FROM v05_applications
           WHERE cid=? AND status<>'cancelled' GROUP BY status""",(cid,)).fetchall()}
    applications = sum(counts.values())
    selected = sum(counts.get(k,0) for k in ('selected','submitted','completed'))
    done = counts.get('completed',0)
    recent = store.count(c,"SELECT COUNT(*) AS n FROM v05_applications WHERE cid=? AND status<>'cancelled' AND created>=?",(cid,start)) if start else 0
    saved = store.count(c,'SELECT COUNT(*) AS n FROM v152_saved WHERE cid=?',(cid,))
    def ratio(n,d):
        return f'{100*n/d:.1f}%' if d else '—'
    stats = [('상세 조회',f'{total:,}회'),('관심 저장',f'{saved:,}명'),('유효 신청',f'{applications:,}명'),
             ('신청 전환율',ratio(recent,total)),('모집 달성률',ratio(applications,r['capacity'])),
             ('선정 인원',f'{selected}명'),('리뷰 제출',f"{done+counts.get('submitted',0)}명"),
             ('리뷰 완료율',ratio(done,selected))]
    tips = []
    if store.campaign_open(r,m) and applications < r['capacity']:
        if not total:
            tips.append('공고 상세에서 공유 링크를 복사해 브랜드 채널에 소개해 보세요.')
        if not m or not m['benefit'].strip():
            tips.append('제공 상품의 수량이나 이용 금액을 혜택에 적어 보세요.')
        if r['minimum']:
            tips.append('최소 방문자 조건을 낮출 수 있는지 검토해 보세요.')
        if m and m['closes'] <= (date.fromisoformat(store.today())+timedelta(days=3)).isoformat():
            tips.append('마감이 가까워졌습니다. 모집 기간 연장을 검토해 보세요.')
    if counts.get('applied'):
        tips.append('선정을 기다리는 신청자가 있습니다. 신청자 관리에서 확인하세요.')
    if counts.get('submitted'):
        tips.append('검토를 기다리는 리뷰가 있습니다.')
    return dict(r=r,stats=stats,tips=tips,visits=visits,total=total,sources=SOURCES,
                start=start,recent=recent,done=done)


def metadata(path,title,description):
    return dict(url=BASE+path,title=title+' | 체험단 설계소',
                description=' '.join(description.split())[:155],image=BASE+'/static/share153.png')


def campaign_meta(r,m):
    desc = f"{r['region']} · {r['category']} · {r['channel']} 체험단 {r['capacity']}명 모집"
    if m:
        desc += f" · {m['closes']} 마감 · {m['benefit']}"
    return metadata('/campaign/'+str(r['id']),r['title'],desc)


def facets(c):
    day = store.today()
    groups = {}
    for field,label in [('region','지역'),('category','분야')]:
        rows = c.execute(f'SELECT DISTINCT a.{field} AS name'+LIVE+' ORDER BY name',(day,day)).fetchall()
        groups[label] = {x['name']:'/direct?'+urlencode({field:x['name']}) for x in rows if x['name']}
    return groups


def directory_meta(groups):
    options = {url:name for group in groups.values() for name,url in group.items()}
    path = '/direct'
    params = request.args.to_dict()
    page = params.pop('page','1')
    if params:
        path += '?' + urlencode(params)
    if (params and path not in options) or not page.isascii() or not page.isdigit() or len(page)>5:
        return None
    title = options.get(path,'')+' 체험단 직접 모집'
    if int(page)>1:
        path += ('&' if params else '?')+'page='+str(int(page))
        title += ' '+str(int(page))+'페이지'
    return metadata(path,title.strip(),title+' 공고에서 제공 혜택과 신청 조건을 확인하고 리뷰어로 참여하세요.')


def install(app,db,page,require,user):
    @app.before_request
    def valid_campaign_id153():
        if (request.view_args or {}).get('cid',0) > 9223372036854775807:
            abort(404)

    @app.post('/campaign/<int:cid>/view')
    def view153(cid):
        u = user()
        source = request.form.get('source','')
        if source not in SOURCES:
            abort(400)
        if any(x in request.user_agent.string.lower() for x in ('bot','spider','crawler','preview')):
            return '',204
        with db() as c:
            r = store.one(c,'SELECT * FROM campaigns WHERE id=?',(cid,))
            m = store.one(c,'SELECT * FROM v05_campaigns WHERE cid=?',(cid,))
            if store.campaign_open(r,m) and not (u and u['id']==r['owner']):
                c.execute("""INSERT INTO v152_views(cid,source,views,started) VALUES(?,?,1,?)
                             ON CONFLICT(cid,source) DO UPDATE SET views=v152_views.views+1""",
                          (cid,source,store.stamp()))
        return '',204

    @app.get('/campaign/<int:cid>/stats')
    def stats153(cid):
        u = require('advertiser')
        with db() as c:
            data = owned_stats(c,cid,u['id'])
        body = render_template('stats153.html',paid=policy.paid(u['plan']),**data)
        return Response(page('{{report|safe}}',report=body,seo153=None),
                        headers={'Cache-Control':'private, no-store'})

    @app.post('/campaign/<int:cid>/save')
    def save153(cid):
        uid = require('reviewer')['id']
        with db() as c:
            if request.form.get('remove')=='1':
                c.execute('DELETE FROM v182_interest WHERE cid=? AND reviewer=?',(cid,uid))
                c.execute('DELETE FROM v152_saved WHERE cid=? AND reviewer=?',(cid,uid))
            else:
                r = store.one(c,'SELECT * FROM campaigns WHERE id=?',(cid,))
                m = store.one(c,'SELECT * FROM v05_campaigns WHERE cid=?',(cid,))
                if not store.campaign_open(r,m):
                    abort(404)
                c.execute('INSERT INTO v182_interest VALUES(?,?,?) ON CONFLICT(cid,reviewer) DO NOTHING',(cid,uid,store.stamp()))
                c.execute('INSERT INTO v152_saved(cid,reviewer) VALUES(?,?) ON CONFLICT(cid,reviewer) DO NOTHING',(cid,uid))
        return redirect('/direct/saved' if request.form.get('list') else f'/campaign/{cid}',303)

    @app.get('/direct/saved')
    def saved153():
        uid = require('reviewer')['id']
        with db() as c:
            rows = c.execute("""SELECT a.id,a.title,m.closes,m.status FROM v152_saved f
                JOIN campaigns a ON a.id=f.cid LEFT JOIN v05_campaigns m ON m.cid=a.id
                WHERE f.reviewer=? ORDER BY a.id DESC""",(uid,)).fetchall()
        return page("""<h1>관심 공고 · 직접 모집</h1><a href="/direct">모집 공고 보기</a>
        {% for r in rows %}<section><a href="/campaign/{{r.id}}?src=saved">{{r.title}}</a>
        {% if r.status and (r.status!='open' or r.closes<today) %} · 모집 종료{% endif %}
        <form method="post" action="/campaign/{{r.id}}/save"><input type="hidden" name="csrf" value="{{token}}">
        <input type="hidden" name="list" value="1"><button name="remove" value="1">관심 해제</button></form>
        </section>{% else %}<p>저장한 직접 모집 공고가 없습니다.</p>{% endfor %}""",rows=rows,today=store.today(),seo153=None)

    @app.get('/robots.txt')
    def robots153():
        return Response('User-agent: *\nAllow: /\nSitemap: '+BASE+'/sitemap.xml\n',mimetype='text/plain')

    @app.get('/sitemap.xml')
    def sitemap153():
        day = store.today()
        with db() as c:
            paths = ['/','/direct']+[v for group in facets(c).values() for v in group.values()]
            rows = c.execute('SELECT a.id'+LIVE+' ORDER BY a.id DESC LIMIT 50000',(day,day)).fetchall()
        root = ET.Element('urlset',xmlns='http://www.sitemaps.org/schemas/sitemap/0.9')
        for path in (paths+['/campaign/'+str(r['id']) for r in rows])[:50000]:
            ET.SubElement(ET.SubElement(root,'url'),'loc').text = BASE+path
        return Response(ET.tostring(root,encoding='utf-8',xml_declaration=True),mimetype='application/xml')
