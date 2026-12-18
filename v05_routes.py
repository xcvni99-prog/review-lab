"""V0.5 views; existing Flask application owns sessions, CSRF and database."""
from external_query import ACTIVE_SOURCE
from datetime import date,timedelta
from urllib.parse import urlsplit
import json
import v130_store as content130
from flask import request,redirect,abort,send_file
import v05_policy as policy
import v05_store as s
import payment_checkout as checkout
import growth153
import promo160
import lab18
import campaign170
import direct150
import v111_ads
import v12_accounts as accounts
import v121_members as members121

# The HTML stays within the existing page wrapper and pastel style.
F='<input type="hidden" name="csrf" value="{{ token }}">'
CAT='{% for cat in cats %}<label><input type="checkbox" name="categories" value="{{cat}}" {% if cat in selected %}checked{% endif %}>{{cat}}</label>{% endfor %}'

def url(value,optional=False):
    value=(value or '').strip()
    if not value and optional:return ''
    try:p=urlsplit(value)
    except ValueError:abort(400)
    if len(value)>2048 or p.scheme not in ('http','https') or not p.hostname or p.username or p.password:abort(400)
    return value

def text(name,required=False,n=2000):
    value=request.form.get(name,'').strip()
    if (required and not value) or len(value)>n:abort(400)
    return value

def number(name,default=0):
    try:v=int(request.form.get(name,default))
    except (TypeError,ValueError):abort(400)
    if not 0<=v<=2147483647:abort(400)
    return v

def day(name,default):
    try:return date.fromisoformat(request.form.get(name,default) or default).isoformat()
    except ValueError:abort(400)

def install(app,db,page,require,user,admin_allowed):
    with db() as c:s.migrate(c, bool(__import__('os').environ.get('DATABASE_URL')))
    def render(body,**kw):return page(body,cats=policy.CATEGORIES,channels=policy.CHANNELS,kinds170=campaign170.KINDS,schedule170=campaign170.SCHEDULE,ch170=campaign170.CHANNELS,**kw)
    def admin():
        u=require()
        if not admin_allowed(u):abort(403)
        return u
    def perform(fn):
        try:
            with db() as c:return fn(c)
        except ValueError as exc:return page('<section>{{error}}</section>',error=str(exc)),400
    def profile_data(c,uid):
        p=s.one(c,'SELECT * FROM v05_profiles WHERE uid=?',(uid,))
        ch=c.execute('SELECT * FROM v05_channels WHERE uid=? ORDER BY channel',(uid,)).fetchall()
        return p,ch
    @app.get('/dashboard')
    def v05_dashboard():
        u=require()
        with db() as c:
            if u['role']=='reviewer':rows=c.execute('SELECT a.*,c.title,c.reward FROM v05_applications a JOIN campaigns c ON c.id=a.cid WHERE a.reviewer=? ORDER BY a.created DESC',(u['id'],)).fetchall()
            else:rows=c.execute('SELECT c.*,m.status,m.opens,m.closes,(SELECT COUNT(*) FROM v05_applications a WHERE a.cid=c.id) AS applicants FROM campaigns c LEFT JOIN v05_campaigns m ON m.cid=c.id WHERE c.owner=? ORDER BY c.id DESC',(u['id'],)).fetchall()
        return render('''<h1>내 대시보드</h1><div class="v11-stats"><section>{{'전체 신청' if u.role=='reviewer' else '등록 공고'}}<strong>{{rows|length}}건</strong></section><section>{{'선정·제출' if u.role=='reviewer' else '전체 신청자'}}<strong>{{(rows|selectattr('status','in',['selected','submitted'])|list|length) if u.role=='reviewer' else (rows|sum(attribute='applicants'))}}건</strong></section><section>현재 이용 등급<strong>{{u.plan}}</strong></section></div><section><b>{{u.plan}}</b> · {{u.name}}<p><a class="btn" href="/profile">프로필 관리</a> <a class="btn light" href="/collaboration">협업 센터</a> <a class="btn light" href="/ads">광고센터</a> {% if u.role=='reviewer' %}<a class="btn light" href="/portfolio">포트폴리오</a> <a href="/mediakit">미디어킷</a> <a href="/reviewer/opportunities">수익 기회 전용관</a>{% else %}<a class="btn" href="/campaign/new">공고 작성</a> <a href="/reviewers?saved=1">관심 리뷰어</a> <a href="/brands">브랜드</a> <a href="/campaign/templates">공고 템플릿</a>{% endif %}</p></section><section><h2>{{'신청 및 활동 이력' if u.role=='reviewer' else '내 모집 공고'}}</h2>{% for r in rows %}<p><a href="/campaign/{{r.cid if u.role=='reviewer' else r.id}}">{{r.title}}</a> · {{labels.get(r.status,'모집 중')}} {% if u.role=='advertiser' %}· 신청 {{r.applicants}}명 <a href="/campaign/{{r.id}}/edit">수정</a> <a href="/campaign/{{r.id}}/applicants">신청자 관리</a>{% elif r.status in ['selected','submitted'] %}<a href="/campaign/{{r.cid}}/review">리뷰 등록</a>{% endif %}</p>{% else %}아직 활동 내역이 없습니다.{% endfor %}</section>''',u=u,rows=rows,labels={'applied':'신청','selected':'선정','rejected':'미선정','cancelled':'취소','submitted':'제출','completed':'완료','closed':'마감','open':'모집 등록'})
    def profile():
        u=require()
        if request.method=='POST':
            # Keep existing form validation and backwards compatibility.
            visitors=number('visitors'); rawcats=request.form.getlist('categories'); oldcat=text('category',n=100)
            cats=rawcats or ([oldcat] if oldcat else [])
            if any(x not in policy.CATEGORIES for x in rawcats):abort(400)
            inputs=[]
            for i,ch in enumerate(policy.CHANNELS):
                if 'sns'+str(i) in request.form:inputs.append((ch,url(request.form.get('sns'+str(i)),True),number('followers'+str(i))))
            bio=text('bio');business=text('business',n=200);website=url(request.form.get('website'),True)
            with db() as c:
                c.execute('UPDATE users SET category=?,channel=?,region=?,visitors=?,public=? WHERE id=?',(cats[0] if cats else oldcat,text('channel',n=100) or next((x[0] for x in inputs if x[1]),u['channel']),text('region',n=100),visitors,int('public' in request.form),u['id']))
                s.save_profile(c,u['id'],bio,cats,business,website)
                for ch,link,n in inputs:s.save_channel(c,u['id'],ch,link,n)
            return redirect('/ads' if checkout.safe_return(request.form.get('next'))=='/ads' else '/dashboard')
        with db() as c:p,links=profile_data(c,u['id'])
        return render('<h1>프로필 관리</h1><p><a href="/account">닉네임·휴대폰·업체 정보 관리</a></p><section><form method="post">'+F+'''<input type="hidden" name="next" value="{{destination}}"><label>자기소개<textarea name="bio">{{p.bio if p else ''}}</textarea></label><label>활동 지역<input name="region" value="{{u.region}}"></label><label>일 방문자 (자기 신고)<input name="visitors" type="number" min="0" value="{{u.visitors}}"></label><h3>활동 분야</h3><div class="grid">'''+CAT+'''</div>{% if u.role=='reviewer' %}<h3>SNS 활동 채널</h3>{% for ch in channels %}{% set l=links.get(ch) %}<label>{{ch}}<input type="url" name="sns{{loop.index0}}" value="{{l.url if l else ''}}" placeholder="채널 URL"><input type="number" min="0" name="followers{{loop.index0}}" value="{{l.followers if l else 0}}" placeholder="팔로워 (자기 신고)"></label>{% endfor %}{% else %}<label>사업자·업체 정보<input name="business" value="{{p.business if p else ''}}"></label><label>업체 홈페이지<input type="url" name="website" value="{{p.website if p else ''}}"></label>{% endif %}<label><input type="checkbox" name="public" {% if u.public %}checked{% endif %}>공개 프로필 및 검색 노출 동의</label><button>저장</button></form></section>''',u=u,p=p,destination=checkout.safe_return(request.args.get('next')),selected=s.categories(p['categories']) if p else [u['category']],links={x['channel']:x for x in links})
    app.view_functions['profile']=profile
    def plans():
        member=user();state=None
        if member:
            with db() as c:state=checkout.subscription_state(c,member['id'])
        return render('''<h1>요금제</h1><p>월 자동결제 구독료와 홍보 광고는 별도 · 회원 간 거래 수수료 0%</p>
        {% if not enabled %}<section>온라인 결제 준비 중입니다. 가격 및 혜택은 아래에서 확인할 수 있습니다.</section>{% endif %}
        <p><a href="/billing">구독 및 결제 관리</a> · <a href="/ads">홍보 광고</a> · <a href="/refund-policy">결제·환불 안내</a></p>
        {% for role,label in [('reviewer','리뷰어'),('advertiser','광고주')] %}<h2>{{label}}</h2><div class="grid">{% for plan in plans %}
        <section class="v11-plan" data-tier="{{plan}}"><b>{{plan}}</b><h2>{{'{:,}'.format(prices[role][loop.index0])}}원 / 월</h2><p>홍보 광고 추가 할인 {{discounts[plan]}}%</p>
        {% if role=='reviewer' %}<p>{{['체험단 탐색','수익 기회 확대','전문 리뷰어'][loop.index0]}}</p>{% else %}<p>{{['기본 체험단 모집','마케팅 효율 향상','전문 캠페인 운영'][loop.index0]}}</p>{% endif %}
        {% if not member %}<a class="btn" href="{{signup[role]}}">{{'무료로 시작' if plan=='FREE' else plan+' 가입 후 신청'}}</a> <a href="{{signin[role]}}">로그인</a>
        {% elif member.role!=role %}<p>{{label}} 회원 전용 요금제</p>
        {% elif plan=='FREE' %}{% if member.plan=='FREE' %}<p>현재 이용 등급</p>{% else %}<a class="btn light" href="/billing">구독 관리 및 FREE 전환 안내</a>{% endif %}
        {% else %}{% if member.plan==plan %}<p>현재 이용 등급</p>{% endif %}
        {% if state.blocked or (state.pending and (state.pending|length != 1 or state.pending[0].plan != plan)) %}<a class="btn light" href="/billing">기존 구독·신청 관리</a>
        {% elif enabled %}<form method="post" action="/billing/checkout">'''+F+'''<input type="hidden" name="role" value="{{role}}"><input type="hidden" name="plan" value="{{plan}}"><p>월 {{'{:,}'.format(prices[role][loop.index0])}}원 자동결제 · 해지 전까지 갱신</p><button>{{'결제 이어서 진행' if state.pending else plan+' 결제하기'}}</button></form>
        {% else %}<button disabled>결제 준비 중</button>{% endif %}{% endif %}</section>{% endfor %}</div>
        <section style="overflow:auto"><table style="width:100%;border-collapse:collapse;font-size:14px"><thead><tr>{% for col in ['제공 혜택','FREE','PRO','PREMIUM'] %}<th style="padding:12px;background:#fff4db;text-align:left">{{col}}</th>{% endfor %}</tr></thead><tbody>{% for row in benefits[role] %}<tr>{% for v in row[:4] %}<td style="padding:12px;border-bottom:1px solid #eee;min-width:90px">{{v}}</td>{% endfor %}</tr>{% endfor %}</tbody></table></section>{% endfor %}''',
        member=member,state=state,enabled=checkout.enabled(),signup={r:checkout.auth_url('/register','/plans',r) for r in policy.PRICES},signin={r:checkout.auth_url('/login','/plans',r) for r in policy.PRICES},plans=policy.PLANS,prices=policy.PRICES,discounts=policy.DISCOUNTS,benefits={'reviewer':policy.REVIEWER_BENEFITS,'advertiser':policy.ADVERTISER_BENEFITS})
    app.view_functions['plans']=plans
    @app.route('/portfolio',methods=['GET','POST'])
    def v05_portfolio():
        u=require('reviewer');uid=u['id']
        if request.method=='POST':
            action=request.form.get('action','add')
            if action=='delete':
                with db() as c:c.execute('DELETE FROM v05_portfolio WHERE id=? AND uid=?',(number('id'),uid))
                return redirect('/portfolio')
            ch=text('channel',True);kind=text('kind',True);cat=text('category',True)
            if ch not in policy.CHANNELS or cat not in policy.CATEGORIES or kind not in ('게시물','영상','릴스','클립','쇼츠'):abort(400)
            values=(text('title',True,200),ch,kind,cat,url(request.form.get('url')),url(request.form.get('image'),True),text('description'))
            if action=='edit':
                with db() as c:c.execute('UPDATE v05_portfolio SET title=?,channel=?,kind=?,category=?,url=?,image=?,description=? WHERE id=? AND uid=?',(*values,number('id'),uid))
            else:
                result=perform(lambda c:s.add_portfolio(c,uid,values))
                if isinstance(result,tuple):return result
            return redirect('/portfolio')
        with db() as c:rows=c.execute('SELECT * FROM v05_portfolio WHERE uid=? ORDER BY id DESC',(uid,)).fetchall()
        edit=next((r for r in rows if str(r['id'])==request.args.get('edit')),None)
        return render('<h1>포트폴리오</h1><section><p>{{rows|length}} / {{cap if cap is not none else "무제한"}}개</p><form method="post">'+F+'''<input type="hidden" name="action" value="{{'edit' if edit else 'add'}}"><input type="hidden" name="id" value="{{edit.id if edit else 0}}"><label>제목<input name="title" required value="{{edit.title if edit else ''}}"></label><select name="channel">{% for ch in channels %}<option {% if edit and edit.channel==ch %}selected{% endif %}>{{ch}}</option>{% endfor %}</select><select name="kind">{% for k in ['게시물','영상','릴스','클립','쇼츠'] %}<option {% if edit and edit.kind==k %}selected{% endif %}>{{k}}</option>{% endfor %}</select><select name="category">{% for cat in cats %}<option {% if edit and edit.category==cat %}selected{% endif %}>{{cat}}</option>{% endfor %}</select><label>원본 URL<input type="url" name="url" required value="{{edit.url if edit else ''}}"></label><label>대표 이미지 URL<input type="url" name="image" value="{{edit.image if edit else ''}}"></label><textarea name="description" placeholder="작업물 설명">{{edit.description if edit else ''}}</textarea><button>저장</button></form></section><div class="grid">{% for r in rows %}<section>{% if r.image %}<img src="{{r.image}}" alt="" style="width:100%;max-height:180px;object-fit:cover">{% endif %}<h3><a href="{{r.url}}" target="_blank" rel="noopener noreferrer">{{r.title}}</a></h3><p>{{r.channel}} · {{r.kind}} · {{r.category}}</p><a href="?edit={{r.id}}">수정</a><form method="post">'''+F+'''<input type="hidden" name="action" value="delete"><input type="hidden" name="id" value="{{r.id}}"><button>삭제</button></form></section>{% endfor %}</div>''',rows=rows,edit=edit,cap=policy.limit(u['plan'],'portfolio'))
    @app.get('/reviewer/<int:uid>')
    def v05_reviewer(uid):
        viewer=user()
        with db() as c:
            r=s.one(c,"SELECT * FROM users WHERE id=? AND role='reviewer'",(uid,))
            if not r or (not r['public'] and (not viewer or viewer['id']!=uid)):abort(404)
            r=promo160.member(c,r)
            checks18=lab18.badges(c,uid)
            p,links=profile_data(c,uid)
            can=bool(viewer and policy.can_view_portfolio(viewer['role'],viewer['plan'],viewer['id'],uid))
            rows=c.execute('SELECT * FROM v05_portfolio WHERE uid=? ORDER BY id DESC',(uid,)).fetchall() if can else []
        return render('''<section style="background:#fadde5"><small>리뷰어 프로필</small> {{checks18|join(" · ")}}<h1>{{r.name}}</h1>{% if r.event_badge|default("") %}<small>✦ 얼리버드 · 가입 기념</small>{% endif %}<p>{{r.region}} · {{topics|join(" · ")}}</p></section>{% if request.path.startswith("/reviewer/") %}<p><a class="btn light" href="/collaboration/offer/{{r.id}}">협업 제안</a></p>{% endif %}<section><b>{{r.plan}}</b><p>{{p.bio if p else ''}}</p><p>{{r.region}} · {{topics|join(' · ')}}</p>{% for l in links %}<p><a href="{{l.url}}" target="_blank" rel="noopener noreferrer">{{l.channel}} 바로가기</a> · {{l.followers}}명 (자기 신고)</p>{% endfor %}</section><section><h2>포트폴리오</h2>{% if can %}{% for item in rows %}<p><a href="{{item.url}}" target="_blank" rel="noopener noreferrer">{{item.title}}</a> · {{item.kind}} · {{item.description}}</p>{% else %}등록된 작업물이 없습니다.{% endfor %}{% else %}<p>PRO 이상 광고주만 열람할 수 있습니다.</p><a href="/plans">요금제 보기</a>{% endif %}</section>''',r=r,p=p,links=links,rows=rows,checks18=checks18,can=can,topics=s.categories(p['categories']) if p else [r['category']])
    def reviewers():
        u=user();saved=request.args.get('saved')=='1';cat=request.args.get('category','');q=request.args.get('q','').strip().lower();sort=request.args.get('sort','recent')
        if saved:require('advertiser')
        with db() as c:
            rows=c.execute("SELECT u.id,u.name,CASE WHEN g.plan='PREMIUM' OR u.plan='FREE' THEN COALESCE(g.plan,u.plan) ELSE u.plan END AS plan,u.category,u.region,p.categories,p.bio FROM users u LEFT JOIN (SELECT uid,plan,expires FROM v160_grants UNION ALL SELECT uid,plan,ends AS expires FROM v183_voucher WHERE state='사용') g ON g.uid=u.id AND g.expires>? LEFT JOIN v05_profiles p ON p.uid=u.id WHERE u.role='reviewer' AND u.public=1 ORDER BY u.id DESC",(promo160.now(),)).fetchall()
            fav=c.execute('SELECT reviewer,created FROM v05_favorite_reviewers WHERE uid=?',(u['id'] if u else 0,)).fetchall();fav={x['reviewer']:x['created'] for x in fav}
            ads=s.visible_ads(c,'reviewer',cat) if not saved and cat in policy.CATEGORIES else []
            for ad in ads:c.execute('UPDATE v05_ads SET impressions=impressions+1 WHERE id=?',(ad['id'],))
            ads=content130.enrich_ads(c,ads)
        out=[]
        for r in rows:
            r=dict(r);r['topics']=s.categories(r.get('categories')) or [r['category']]
            if (not saved or r['id'] in fav) and (not cat or cat in r['topics']) and (not q or q in (' '.join([r['name'],*r['topics'],r['region'] or ''])).lower()):out.append(r)
        if sort=='name':out.sort(key=lambda r:r['name'])
        elif sort=='category':out.sort(key=lambda r:(r['topics'][0] if r['topics'] else '',r['name']))
        elif saved:out.sort(key=lambda r:fav[r['id']],reverse=True)
        return render('<h1>{{"관심 리뷰어" if saved else "리뷰어 찾기"}}</h1><form class="v141-inline" method="get"><input name="q" value="{{q}}" placeholder="이름·분야·지역"><select name="category"><option value="">전체 분야</option>{% for c in cats %}<option {% if c==cat %}selected{% endif %}>{{c}}</option>{% endfor %}</select><select name="sort">{% for k,v in [("recent","최근순"),("name","이름순"),("category","카테고리순")] %}<option value="{{k}}" {% if sort==k %}selected{% endif %}>{{v}}</option>{% endfor %}</select>{% if saved %}<input type="hidden" name="saved" value="1">{% endif %}<button>검색</button></form>{% if u and u.role=="advertiser" %}<a href="/reviewers?saved=1">관심 리뷰어</a> · <a href="/reviewers">전체</a>{% endif %}{% if ads %}<section><h2>홍보 리뷰어 · 광고</h2><div class="v130-ad-grid">{% for a in ads %}<article class="v130-ad-card">{% if a.image %}<img src="{{a.image}}" alt="" loading="lazy" referrerpolicy="no-referrer">{% else %}<div class="v130-ad-art" aria-hidden="true">✦</div>{% endif %}<div class="v130-ad-copy"><small>AD · 유료 홍보</small><h3>{{a.business or a.name}}</h3><p>{{a.category}}</p>{% if a.bio %}<p>{{a.bio}}</p>{% endif %}<a class="btn" href="/ads/{{a.id}}/visit">프로필 보기</a></div></article>{% endfor %}</div></section>{% endif %}<div class="grid">{% for r in rows %}<section class="v142-profile-card"><div class="v142-profile-symbol" aria-hidden="true">✦</div><h3><a href="/reviewer/{{r.id}}">{{r.name}}</a></h3><span class="v142-profile-plan">{{r.plan}}</span><p>{{r.topics|join(" · ")}} · {{r.region}}</p>{% if u and u.role=="advertiser" %}<form method="post" action="/reviewers/favorite">'+F+'<input type="hidden" name="reviewer" value="{{r.id}}"><input type="hidden" name="saved" value="{{1 if saved else 0}}"><button name="remove" value="{{1 if r.id in fav else 0}}">{{"저장 해제" if r.id in fav else "관심 등록"}}</button></form>{% endif %}</section>{% else %}<div class="v142-empty"><span aria-hidden="true">✦</span><p>해당 조건의 리뷰어가 없습니다.</p></div>{% endfor %}</div>',rows=out,u=u,saved=saved,cat=cat,q=q,sort=sort,fav=fav,ads=ads)
    def advertiser():
        if request.path=='/reviewers':return reviewers()
        u=user();cat=request.args.get('category','')
        with db() as c:
            rows=c.execute("SELECT u.id,u.name,CASE WHEN g.plan='PREMIUM' OR u.plan='FREE' THEN COALESCE(g.plan,u.plan) ELSE u.plan END AS plan,u.category,p.categories,p.business FROM users u LEFT JOIN (SELECT uid,plan,expires FROM v160_grants UNION ALL SELECT uid,plan,ends AS expires FROM v183_voucher WHERE state='사용') g ON g.uid=u.id AND g.expires>? LEFT JOIN v05_profiles p ON p.uid=u.id WHERE u.role='advertiser' AND u.public=1 ORDER BY u.id DESC",(promo160.now(),)).fetchall()
            ads=s.visible_ads(c,'advertiser',cat) if cat in policy.CATEGORIES else []
            for a in ads:c.execute('UPDATE v05_ads SET impressions=impressions+1 WHERE id=?',(a['id'],))
            ads=content130.enrich_ads(c,ads)
        rows=[r for r in rows if not cat or cat in (s.categories(r['categories']) or [r['category']])]
        return render('''<div class="v141-page-hero"><small>ADVERTISER CENTER</small><h1>광고주 센터</h1><p>리뷰어와 함께 새로운 브랜드 경험을 만들어보세요.</p></div><section class="v141-toolbar">{% if u and u.role=='advertiser' %}<div class="v141-action-group"><h2>공고 관리</h2><div class="v141-management"><a class="btn light" href="/dashboard">내 공고 관리</a><a class="btn" href="/campaign/new">공고 등록</a></div></div>{% endif %}<div class="v141-filter-group"><h2>광고 분야 검색</h2><form class="v141-filter" method="get"><select name="category" aria-label="광고 분야 선택"><option value="">광고 분야 선택</option>{% for c in cats %}<option {% if c==cat %}selected{% endif %}>{{c}}</option>{% endfor %}</select><button>보기</button></form></div></section>{% if ads %}<section><h2>홍보 광고주 · 광고</h2><div class="v130-ad-grid">{% for a in ads %}<article class="v130-ad-card">{% if a.image %}<img src="{{a.image}}" alt="" loading="lazy" referrerpolicy="no-referrer">{% else %}<div class="v130-ad-art" aria-hidden="true">✦</div>{% endif %}<div class="v130-ad-copy"><small>AD · 유료 홍보</small><h3>{{a.business or a.name}}</h3><p>{{a.category}}</p>{% if a.bio %}<p>{{a.bio}}</p>{% endif %}<a class="btn" href="/ads/{{a.id}}/visit">프로필 보기</a></div></article>{% endfor %}</div></section>{% endif %}<section><h2>공개 광고주</h2><div class="v142-directory">{% for r in rows %}<article class="v142-directory-item"><span class="v142-profile-symbol" aria-hidden="true">✦</span><div><h3><a href="/advertiser/{{r.id}}">{{r.name}}</a></h3><p>{{r.business or ''}}</p></div><span class="v142-profile-plan">{{r.plan}}</span></article>{% else %}<div class="v142-empty"><span aria-hidden="true">✦</span><p>공개 광고주가 없습니다.</p></div>{% endfor %}</div></section>''',u=u,cat=cat,rows=rows,ads=ads)
    app.view_functions['advertiser']=advertiser
    @app.get('/advertiser/<int:uid>')
    def v05_advertiser(uid):
        with db() as c:
            r=s.one(c,"SELECT * FROM users WHERE id=? AND role='advertiser' AND public=1",(uid,));p,links=profile_data(c,uid)
            if not r:abort(404)
            r=promo160.member(c,r)
            rows=c.execute('SELECT c.*,m.status,m.opens,m.closes FROM campaigns c LEFT JOIN v05_campaigns m ON m.cid=c.id WHERE c.owner=? ORDER BY c.id DESC',(uid,)).fetchall()
            rows=[x for x in rows if not x['status'] or (x['status']=='open' and x['opens']<=s.today()<=x['closes'])]
            brands=c.execute('SELECT name,description FROM v05_brands WHERE uid=? ORDER BY id DESC',(uid,)).fetchall()
        return render('''<h1>{{r.name}}</h1>{% if r.event_badge|default("") %}<small>✦ 얼리버드 · 가입 기념</small>{% endif %}<p><a class="btn light" href="/collaboration/offer/{{r.id}}">협업 제안</a></p><section><p>{{p.business if p else ''}}</p><p>{{p.bio if p else ''}}</p>{% if p and p.website %}<a href="{{p.website}}" rel="noopener noreferrer">업체 홈페이지</a>{% endif %}</section><section><h2>브랜드</h2>{% for b in brands %}<p>{{b.name}} · {{b.description}}</p>{% else %}등록 브랜드가 없습니다.{% endfor %}</section><section><h2>모집 공고</h2>{% for x in rows %}<p><a href="/campaign/{{x.id}}">{{x.title}}</a></p>{% endfor %}</section>''',r=r,p=p,rows=rows,brands=brands)
    @app.post('/reviewers/favorite')
    def v05_favorite():
        u=require('advertiser');result=perform(lambda c:s.save_favorite(c,u['id'],number('reviewer'),request.form.get('remove')=='1'))
        return result if isinstance(result,tuple) else redirect('/reviewers'+('?saved=1' if request.form.get('saved')=='1' else ''))
    @app.route('/brands',methods=['GET','POST'])
    def v05_brands():
        u=require('advertiser');uid=u['id']
        if request.method=='POST':
            def change(c):
                locked=s.lock_member(c,uid)
                if request.form.get('action')=='delete':c.execute('DELETE FROM v05_brands WHERE id=? AND uid=?',(number('id'),uid));return
                if request.form.get('action')=='edit':c.execute('UPDATE v05_brands SET name=?,description=? WHERE id=? AND uid=?',(text('name',True,200),text('description'),number('id'),uid));return
                if not policy.allowed(locked['plan'],'brand',s.count(c,'SELECT COUNT(*) AS n FROM v05_brands WHERE uid=?',(uid,))):raise ValueError('브랜드 등록 한도')
                c.execute('INSERT INTO v05_brands(uid,name,description) VALUES(?,?,?)',(uid,text('name',True,200),text('description')))
            result=perform(change);return result if isinstance(result,tuple) else redirect('/brands')
        with db() as c:rows=c.execute('SELECT * FROM v05_brands WHERE uid=? ORDER BY id DESC',(uid,)).fetchall()
        return render('<h1>브랜드 관리</h1><section><form method="post" class="brand-form">'+F+'<input name="name" required placeholder="브랜드명"><textarea name="description" placeholder="브랜드 정보"></textarea><button>등록</button></form></section>{% for r in rows %}<section><form method="post" class="brand-form brand-edit">'+F+'<input type="hidden" name="id" value="{{r.id}}"><input name="name" value="{{r.name}}"><textarea name="description">{{r.description}}</textarea><button name="action" value="edit">수정</button><button name="action" value="delete">삭제</button></form></section>{% endfor %}',rows=rows)
    campaign_form='''<h1>{{heading}}</h1><section>{% if quota is defined %}<p>이번 달 등록 가능 · {{quota}}</p>{% endif %}{% if guest|default(false) %}<p>같은 탭에서 30분간 임시 보관합니다. 개인정보는 입력하지 마세요.</p><noscript>임시 작성에는 자바스크립트가 필요합니다.</noscript>{% endif %}<form method="post" enctype="multipart/form-data" {% if quota is defined or guest|default(false) %}id="wizard150" data-guest="{{1 if guest|default(false) else 0}}" data-quota="{{quota|default("")}}"{% endif %}>'''+F+'''{% for k,n in [('title','제목'),('category','분야'),('channel','채널'),('region','지역'),('minimum','최소 방문자'),('reward','원고료'),('capacity','모집 인원')] %}<label>{{n}}{% if k in ['minimum','reward','capacity'] %}<input name="{{k}}" type="number" min="{{1 if k=='capacity' else 0}}" value="{{r.get(k,1 if k=='capacity' else 0)}}" required>{% elif k=='category' or k=='channel' %}<select name="{{k}}">{% for v in ((cats if k=='category' else ch170)|list + ([r[k]] if r.get(k) and r[k] not in (cats if k=='category' else ch170) else [])) %}<option {% if v==r.get(k) %}selected{% endif %}>{{v}}</option>{% endfor %}</select>{% else %}<input name="{{k}}" value="{{r.get(k,'')}}" required>{% endif %}</label>{% endfor %}<label>모집 시작일<input type="date" name="opens" value="{{r.get('opens',today)}}" required></label><label>모집 마감일<input type="date" name="closes" value="{{r.get('closes',default_end)}}" required></label><label>제공 혜택<input name="benefit" value="{{r.get('benefit','')}}"></label><label>신청 조건<textarea name="conditions">{{r.get('conditions','')}}</textarea></label><label>모집 상세 내용<textarea name="description">{{r.get('description','')}}</textarea></label>{% include "fields170.html" %}<button>저장</button></form></section>'''
    def campaign_values():
        start=day('opens',s.today());end=day('closes',(date.fromisoformat(s.today())+timedelta(days=30)).isoformat())
        if end<start:abort(400)
        return (text('title',True,200),text('category',True,100),text('channel',True,100),text('region',True,100),number('minimum'),number('reward'),number('capacity')), (start,end,text('benefit'),text('conditions'),text('description',n=8000))
    def campaign_data(c,cid):
        r=s.one(c,'SELECT * FROM campaigns WHERE id=?',(cid,));m=s.one(c,'SELECT * FROM v05_campaigns WHERE cid=?',(cid,))
        return r,m
    def campaign_dict(r,m):return {**dict(r),**(dict(m) if m else {})}
    @app.get('/campaign/start')
    def start150():
        member=user()
        if member:return redirect('/campaign/new' if member['role']=='advertiser' else '/advertiser')
        return render(campaign_form,r={},guest=True,heading='무료 공고 작성',today=s.today(),
                      default_end=(date.fromisoformat(s.today())+timedelta(days=30)).isoformat())

    def campaign_view():
        u=require('advertiser');uid=u['id']
        if request.method=='POST':
            values,meta=campaign_values();result=perform(lambda c:campaign170.create(c,uid,values,meta))
            return result if isinstance(result,tuple) else redirect(f'/campaign/{result}?created=1')
        r={};copy_id=request.args.get('copy',type=int);template_id=request.args.get('template',type=int)
        if copy_id or template_id:
            if not policy.paid(u['plan']):abort(403)
            with db() as c:
                if copy_id:
                    old,m=campaign_data(c,copy_id)
                    if not old or old['owner']!=uid:abort(404)
                    r=campaign_dict(old,m);r["extra170"]=campaign170.get(c,copy_id);r.pop('opens',None);r.pop('closes',None)
                else:
                    t=s.one(c,'SELECT payload FROM v05_templates WHERE id=? AND uid=?',(template_id,uid))
                    if not t:abort(404)
                    r=json.loads(t['payload']);r.pop('opens',None);r.pop('closes',None)
        for k,_ in campaign170.SCHEDULE:r.get("extra170",{}).pop(k,None)
        with db() as c:quota=direct150.remaining(c,u)
        return render(campaign_form,r=r,quota=quota,heading='공고 등록',today=s.today(),default_end=(date.fromisoformat(s.today())+timedelta(days=30)).isoformat())
    app.view_functions['campaign']=campaign_view
    @app.route('/campaign/<int:cid>/edit',methods=['GET','POST'])
    def v05_edit_campaign(cid):
        u=require('advertiser');uid=u['id']
        with db() as c:
            r,m=campaign_data(c,cid)
            x=campaign170.get(c,cid)
            if not r or r['owner']!=uid:abort(404)
        if request.method=='POST':
            values,meta=campaign_values()
            def edit(c):
                locked=s.lock_member(c,uid);c.execute('UPDATE campaigns SET id=id WHERE id=?',(cid,))
                if values[-1]<1 or values[-1]<s.count(c,"SELECT COUNT(*) AS n FROM v05_applications WHERE cid=? AND status IN ('selected','submitted','completed')",(cid,)):raise ValueError('선정 인원보다 적게 변경할 수 없습니다.')
                if meta[0]>s.today() and not policy.paid(locked['plan']):raise ValueError('예약 등록은 PRO 이상')
                campaign170.record(c,cid)
                c.execute('UPDATE campaigns SET title=?,category=?,channel=?,region=?,minimum=?,reward=?,capacity=? WHERE id=? AND owner=?',(*values,cid,uid))
                c.execute('INSERT INTO v05_campaigns(cid,opens,closes,benefit,conditions,description) VALUES(?,?,?,?,?,?) ON CONFLICT(cid) DO UPDATE SET opens=excluded.opens,closes=excluded.closes,benefit=excluded.benefit,conditions=excluded.conditions,description=excluded.description',(cid,*meta))
                campaign170.save(c,cid,values,meta)
            result=perform(edit);return result if isinstance(result,tuple) else redirect('/campaign/'+str(cid))
        return render(campaign_form,r=dict(campaign_dict(r,m),extra170=x),heading='공고 수정',today=s.today(),default_end=(date.fromisoformat(s.today())+timedelta(days=30)).isoformat())
    def detail(cid):
        u=user()
        with db() as c:
            r,m=campaign_data(c,cid)
            if not r:abort(404)
            x=campaign170.get(c,cid)
            x["verified"]=lab18.badges(c,r["owner"])
            x["updated"]=s.one(c,"SELECT MAX(recorded) AS stamp FROM v173_terms WHERE cid=? AND reviewer=0",(cid,))["stamp"] or str(r["created"])
            x["similar"]=c.execute("""SELECT b.id,b.title FROM campaigns b JOIN v05_campaigns w ON w.cid=b.id
                WHERE b.id<>? AND w.status='open' AND w.opens<=? AND w.closes>=? AND (b.category=? OR b.region=?)
                ORDER BY b.id DESC LIMIT 3""",(cid,s.today(),s.today(),r['category'],r['region'])).fetchall()
            own=bool(u and u['id']==r['owner']);a=s.one(c,'SELECT * FROM v05_applications WHERE cid=? AND reviewer=?',(cid,u['id'] if u else 0))
            if m and m['opens']>s.today() and not own:abort(404)
            saved=bool(u and u['role']=='reviewer' and s.one(c,'SELECT cid FROM v152_saved WHERE cid=? AND reviewer=?',(cid,u['id'])))
            n=s.count(c,"SELECT COUNT(*) AS n FROM v05_applications WHERE cid=? AND status<>'cancelled'",(cid,))
        return render('{% if opened and not own %}<span hidden data-visit153="/campaign/{{r.id}}/view" data-token="{{token}}"></span>{% endif %}<h1>{{r.title}}</h1>{% include "detail170.html" %}{% if own %}<a class="btn" href="/campaign/{{r.id}}/stats">모집 성과</a>{% elif u and u.role=="reviewer" and (opened or saved) %}<form method="post" action="/campaign/{{r.id}}/save"><input type="hidden" name="csrf" value="{{token}}"><button name="remove" value="{{1 if saved else 0}}">{{"관심 해제" if saved else "관심 저장"}}</button> <a href="/direct/saved">관심 공고 보기</a></form>{% endif %}<section><p>{{r.category}} · {{r.channel}} · {{r.region}}</p><p>모집 {{r.capacity}}명 · 신청 {{n}}명 · 원고료 {{r.reward}}원</p><p>최소 방문자 {{r.minimum}}명</p>{% if m %}<p>모집 {{m.opens}} ~ {{m.closes}}</p><p>제공 혜택: {{m.benefit}}</p><p>신청 조건: {{m.conditions}}</p><p style="white-space:pre-wrap">{{m.description}}</p>{% endif %}<p id="participate17">{{"모집 중" if opened else "모집 종료 또는 예정"}}</p>{% if own %}<a class="btn" href="/campaign/{{r.id}}/edit">수정</a> <a class="btn" href="/campaign/{{r.id}}/applicants">신청자 관리</a> <a href="/match/{{r.id}}">리뷰어 추천</a><form method="post" action="/campaign/{{r.id}}/close">'+F+'<button>모집 마감</button></form>{% if u.plan!="FREE" %}<a href="/campaign/new?copy={{r.id}}">공고 복제</a> <form method="post" action="/campaign/templates">'+F+'<input type="hidden" name="cid" value="{{r.id}}"><input name="name" placeholder="템플릿 이름" required><button>템플릿 저장</button></form>{% endif %}{% elif u and u.role=="reviewer" %}{% if a and a.status!="cancelled" %}<p>신청 상태: {{labels.get(a.status,a.status)}}</p>{% if a.status=="applied" %}<form method="post" action="/campaign/{{r.id}}/cancel">'+F+'<button>신청 취소</button></form>{% elif a.status in ["selected","submitted"] %}<a class="btn" href="/campaign/{{r.id}}/review">리뷰 등록</a>{% endif %}{% elif opened %}<form method="post" action="/campaign/{{r.id}}/apply">'+F+'<textarea name="message" placeholder="신청 메시지"></textarea><button>체험단 신청</button></form>{% endif %}{% elif not u and opened %}<a class="btn" href="/login?next=/campaign/{{r.id}}&amp;role=reviewer">로그인 후 신청</a>{% endif %}</section>{% if opened %}<section class="d150-share" {% if own and request.args.get("created")=="1" %}data-created="1"{% endif %}><h2>{% if own and request.args.get("created")=="1" %}공고 등록 완료 · {% endif %}공고 공유</h2><input aria-label="공고 주소" readonly value="https://review-lab.onrender.com/campaign/{{r.id}}?src=share"><button type="button">링크 복사</button> <a href="/campaign/{{r.id}}/qr.svg" download>QR코드 다운로드</a><span role="status"></span></section>{% endif %}',u=u,r=r,m=m,own=own,a=a,n=n,saved=saved,x=x,seo153=growth153.campaign_meta(r,m) if s.campaign_open(r,m) else None,opened=s.campaign_open(r,m),labels={'applied':'신청','selected':'선정','submitted':'제출','rejected':'미선정','completed':'완료'})
    app.view_functions['detail']=detail
    @app.post('/campaign/<int:cid>/close')
    def v05_close(cid):
        u=require('advertiser')
        with db() as c:
            r,m=campaign_data(c,cid)
            if not r or r['owner']!=u['id']:abort(404)
            c.execute('UPDATE campaigns SET id=id WHERE id=?',(cid,))
            c.execute("INSERT INTO v05_campaigns(cid,status,opens,closes) VALUES(?,'closed',?,?) ON CONFLICT(cid) DO UPDATE SET status='closed'",(cid,s.today(),s.today()))
        return redirect('/campaign/'+str(cid))
    @app.post('/campaign/<int:cid>/apply')
    def v05_apply(cid):
        u=require('reviewer');result=perform(lambda c:campaign170.apply(c,u['id'],cid,text('message')))
        return result if isinstance(result,tuple) else redirect('/campaign/'+str(cid))
    @app.post('/campaign/<int:cid>/cancel')
    def v05_cancel(cid):
        u=require('reviewer')
        with db() as c:
            c.execute('UPDATE campaigns SET id=id WHERE id=?',(cid,))
            c.execute("UPDATE v05_applications SET status='cancelled' WHERE cid=? AND reviewer=? AND status='applied'",(cid,u['id']))
        return redirect('/campaign/'+str(cid))
    @app.route('/campaign/<int:cid>/applicants',methods=['GET','POST'])
    def v05_applicants(cid):
        u=require('advertiser');uid=u['id']
        with db() as c:
            r,m=campaign_data(c,cid)
            if not r or r['owner']!=uid:abort(404)
        if request.method=='POST':
            who=number('reviewer');status=text('status',True)
            if status=='completed':
                with db() as c:
                    c.execute('UPDATE campaigns SET id=id WHERE id=?',(cid,))
                    c.execute("UPDATE v05_applications SET status='completed' WHERE cid=? AND reviewer=? AND status='submitted'",(cid,who))
            else:
                result=perform(lambda c:s.decide(c,uid,cid,who,status))
                if isinstance(result,tuple):return result
            return redirect('/campaign/'+str(cid)+'/applicants')
        with db() as c:rows=c.execute('SELECT a.*,u.name FROM v05_applications a JOIN users u ON u.id=a.reviewer WHERE a.cid=? ORDER BY a.created DESC',(cid,)).fetchall()
        return render('<h1>신청자 관리</h1><a href="/terms/{{r.id}}">신청자 비교 및 조건 변경 이력</a><h2>{{r.title}}</h2><p><a href="/collaboration/applicants/{{r.id}}">신청자 자동 분류 (PRO 이상)</a> · <a href="/collaboration/jobs">캠페인 관리</a></p>{% for a in rows %}<section><h3><a href="/reviewer/{{a.reviewer}}">{{a.name}}</a></h3><p>{{a.message}} · {{labels.get(a.status,a.status)}}</p>{% if a.review_url %}<p><a href="{{a.review_url}}" rel="noopener noreferrer">{{a.review_title}}</a> · {{a.review_note}}</p>{% endif %}<form method="post">'+F+'<input type="hidden" name="reviewer" value="{{a.reviewer}}">{% if a.status in ["applied","selected","rejected"] %}<button name="status" value="selected">선정</button><button name="status" value="rejected">미선정</button>{% elif a.status=="submitted" %}<button name="status" value="completed">완료 확인</button>{% endif %}</form></section>{% else %}<section>신청자가 없습니다.</section>{% endfor %}',r=r,rows=rows,labels={'applied':'신청','selected':'선정','rejected':'미선정','cancelled':'취소','submitted':'리뷰 제출','completed':'완료'})
    @app.route('/campaign/<int:cid>/review',methods=['GET','POST'])
    def v05_review(cid):
        u=require('reviewer');uid=u['id']
        with db() as c:
            a=s.one(c,'SELECT * FROM v05_applications WHERE cid=? AND reviewer=?',(cid,uid));r,_=campaign_data(c,cid)
            if not a or not r or a['status'] not in ('selected','submitted'):abort(403)
        if request.method=='POST':
            link=url(request.form.get('url'));title=text('title',True,200);note=text('note')
            with db() as c:
                c.execute('UPDATE campaigns SET id=id WHERE id=?',(cid,))
                c.execute("UPDATE v05_applications SET review_url=?,review_title=?,review_note=?,status='submitted' WHERE cid=? AND reviewer=? AND status IN ('selected','submitted')",(link,title,note,cid,uid))
            return redirect('/dashboard')
        return render('<h1>리뷰 등록</h1><section><h2>{{r.title}}</h2><a href="/collaboration/jobs">캠페인 미션 및 진행 이력</a></section><section style="background:linear-gradient(110deg,#fff4db,#fce9e8,#e4ddf7)"><small>KEYWORD LAB · 키워드 설계소</small><h2>정성껏 작성한 리뷰, 검색 노출까지 준비하셨나요?</h2><p>리뷰 등록 전 SEO 원고 진단, 키워드 분석, 콘텐츠 기획으로 완성도를 높여보세요.</p><a class="btn" target="_blank" rel="noopener noreferrer" href="https://keyword-lab.onrender.com/">키워드 설계소 이용하기</a></section><section><form method="post">'+F+'<label>리뷰 제목<input name="title" value="{{a.review_title}}" required></label><label>게시물 주소<input type="url" name="url" value="{{a.review_url}}" required></label><textarea name="note" placeholder="광고주 전달 내용">{{a.review_note}}</textarea><button>리뷰 제출</button></form></section>',r=r,a=a)
    @app.route('/campaign/templates',methods=['GET','POST'])
    def v05_templates():
        u=require('advertiser');uid=u['id']
        if not policy.paid(u['plan']):return render('<h1>공고 템플릿</h1><section>PRO 이상 회원 전용입니다. <a href="/plans">요금제</a></section>'),403
        if request.method=='POST':
            def change(c):
                locked=s.lock_member(c,uid)
                if request.form.get('action')=='delete':c.execute('DELETE FROM v05_templates WHERE id=? AND uid=?',(number('id'),uid));return
                r,m=campaign_data(c,number('cid'))
                if not r or r['owner']!=uid:abort(404)
                if not policy.allowed(locked['plan'],'template',s.count(c,'SELECT COUNT(*) AS n FROM v05_templates WHERE uid=?',(uid,))):raise ValueError('템플릿 한도')
                values=dict(campaign_dict(r,m),extra170=campaign170.get(c,r["id"]));values={k:values[k] for k in ['title','category','channel','region','minimum','reward','capacity','benefit','conditions','description','extra170'] if k in values}
                c.execute('INSERT INTO v05_templates(uid,name,payload) VALUES(?,?,?)',(uid,text('name',True,200),json.dumps(values,ensure_ascii=False)))
            result=perform(change);return result if isinstance(result,tuple) else redirect('/campaign/templates')
        with db() as c:rows=c.execute('SELECT * FROM v05_templates WHERE uid=? ORDER BY id DESC',(uid,)).fetchall()
        return render('<h1>공고 템플릿</h1><p>내 공고 상세 화면에서 템플릿을 저장할 수 있습니다.</p>{% for r in rows %}<section><b>{{r.name}}</b> <a class="btn" href="/campaign/new?template={{r.id}}">불러오기</a><form method="post">'+F+'<input type="hidden" name="id" value="{{r.id}}"><button name="action" value="delete">삭제</button></form></section>{% endfor %}',rows=rows)
    @app.get('/reviewer/opportunities')
    def v05_opportunities():
        u=require('reviewer')
        if not policy.paid(u['plan']):return render('<h1>수익 기회 전용관</h1><section>PRO 이상 회원 전용입니다. 기존 외부 체험단 기본 검색은 무료로 이용할 수 있습니다. <a href="/plans">요금제 보기</a></section>'),403
        mode=request.args.get('mode','new')
        if mode not in ('new','cash','high'):abort(400)
        if mode=='high' and not policy.premium(u['plan']):abort(403)
        minimum=request.args.get('minimum',100000,type=int)
        if minimum is None or minimum<1:minimum=100000
        now=s.today();since=(date.fromisoformat(now)-timedelta(days=6)).isoformat()
        with db() as c:
            external_sql="SELECT source,url,title,deadline,fee,first_seen FROM external_campaigns WHERE "+ACTIVE_SOURCE+" AND COALESCE(hidden,0)=0 AND deadline>=?"
            internal_sql="SELECT c.id,c.title,c.reward,c.created,m.closes FROM campaigns c LEFT JOIN v05_campaigns m ON c.id=m.cid WHERE (m.cid IS NULL OR (m.status='open' AND m.opens<=? AND m.closes>=?))"
            args=[now];args2=[now,now]
            if mode=='new':external_sql+=' AND first_seen>=?';args.append(since);internal_sql+=' AND c.created>=?';args2.append(since)
            else:
                amount=minimum if mode=='high' else 1;external_sql+=' AND fee>=?';args.append(amount);internal_sql+=' AND c.reward>=?';args2.append(amount)
            external=c.execute(external_sql+(' ORDER BY first_seen DESC' if mode=='new' else ' ORDER BY fee DESC,first_seen DESC')+' LIMIT 100',args).fetchall()
            internal=c.execute(internal_sql+(' ORDER BY c.created DESC' if mode=='new' else ' ORDER BY c.reward DESC,c.id DESC')+' LIMIT 100',args2).fetchall()
        return render('''<h1>수익 기회 전용관</h1><div class="tabs"><a href="?mode=new">신규 체험단 (최근 7일)</a><a href="?mode=cash">현금 원고료 공고</a>{% if u.plan=='PREMIUM' %}<a href="?mode=high">고액 원고료</a>{% endif %}</div>{% if mode=='high' %}<form><input type="hidden" name="mode" value="high"><label>최소 현금 원고료<input type="number" min="1" name="minimum" value="{{minimum}}"></label><button>검색</button></form>{% endif %}<p>확인된 현금 원고료만 사용하며 포인트·상품 가치는 원고료에 합산하지 않습니다.</p><section><h2>외부 체험단</h2>{% for r in external %}<p><a href="{{r.url}}" target="_blank" rel="noopener noreferrer">{{r.title}}</a> · {{r.source}} · {{'{:,}'.format(r.fee)+'원' if r.fee is not none else '현금 원고료 미확인'}} · {{r.deadline}}</p>{% else %}조건에 맞는 공고가 없습니다.{% endfor %}</section><section><h2>자체 체험단</h2>{% for r in internal %}<p><a href="/campaign/{{r.id}}">{{r.title}}</a> · 원고료 {{'{:,}'.format(r.reward)}}원</p>{% else %}조건에 맞는 공고가 없습니다.{% endfor %}</section>''',u=u,mode=mode,minimum=minimum,external=external,internal=internal)
    @app.get('/mediakit')
    def v05_mediakit():
        u=require('reviewer');uid=u['id']
        if not policy.paid(u['plan']):return render('<h1>미디어킷</h1><section>PRO 이상 회원에게 제공됩니다. <a href="/plans">요금제 보기</a></section>'),403
        with db() as c:
            p,links=profile_data(c,uid);rows=c.execute('SELECT * FROM v05_portfolio WHERE uid=? ORDER BY id DESC',(uid,)).fetchall()
            done=s.count(c,"SELECT COUNT(*) AS n FROM v05_applications WHERE reviewer=? AND status='completed'",(uid,))
        advanced=policy.premium(u['plan'])
        if request.args.get('format')=='pdf':
            if not advanced:abort(403)
            from v05_mediakit import make_pdf
            buf=make_pdf(u,p,links,rows,done);return send_file(buf,mimetype='application/pdf',as_attachment=True,download_name='reviewer-mediakit.pdf')
        return render('''<h1>리뷰어 미디어킷</h1><section style="background:#f4edf8"><small>REVIEWER MEDIA KIT · {{'PREMIUM' if advanced else 'PRO'}}</small><h2>{{u.name}}</h2><p>{{p.bio if p else ''}}</p><p>{{u.region}} · {{topics|join(' · ')}}</p><h3>SNS 활동 채널</h3>{% for l in links %}<p><a href="{{l.url}}">{{l.channel}}</a> · {{l.followers}}명 (자기 신고)</p>{% endfor %}{% if advanced %}<h3>협업 완료 {{done}}건</h3>{% endif %}<h3>대표 작업물</h3><div class="grid">{% for x in rows %}<section>{% if advanced and x.image %}<img src="{{x.image}}" alt="" style="max-width:100%">{% endif %}<a href="{{x.url}}">{{x.title}}</a> · {{x.kind}}</section>{% endfor %}</div>{% if advanced %}<a class="btn" href="?format=pdf">PDF 다운로드</a>{% else %}<a href="/plans">PREMIUM 미디어킷 PDF</a>{% endif %}</section>''',u=u,p=p,links=links,rows=rows if advanced else rows[:3],advanced=advanced,done=done,topics=s.categories(p['categories']) if p else [u['category']])
    @app.route('/ads',methods=['GET','POST'])
    def v05_ads():
        u=user();enabled=checkout.enabled()
        if not u:
            if request.method=='POST':abort(403)
            return render('''<h1>광고센터</h1><p>구독과 별개인 일회성 홍보 광고입니다. 로그인 전에도 기간별 가격을 확인할 수 있습니다.</p>
            <section><a class="btn" href="/login?next=/ads">로그인하고 광고 신청</a> <a href="/register?next=/ads">회원가입</a></section>
            {% for role,label in [('reviewer','리뷰어'),('advertiser','광고주')] %}<h2>{{label}} 광고 · 카테고리별 {{slots[role]}}자리</h2><section style="overflow:auto"><table><thead><tr><th>기간</th>{% for plan in plans %}<th>{{plan}}</th>{% endfor %}</tr></thead><tbody>{% for days,prices in pricing[role].items() %}<tr><td>{{days}}일</td>{% for price in prices %}<td>{{'{:,}'.format(price)}}원</td>{% endfor %}</tr>{% endfor %}</tbody></table><p><a href="{{signup[role]}}">{{label}}로 가입</a></p></section>{% endfor %}<p><a href="/plans">요금제 비교</a> · <a href="/refund-policy">결제·환불 안내</a></p>''',plans=policy.PLANS,slots=policy.AD_SLOTS,pricing={r:{d:[policy.ad_price(r,d,plan) for plan in policy.PLANS] for d in policy.AD_PRICES[r]} for r in policy.AD_PRICES},signup={r:checkout.auth_url('/register','/ads',r) for r in policy.PRICES})
        uid=u['id'];role=u['role'];cat=request.args.get('category',policy.CATEGORIES[0]);starts=request.args.get('starts') or s.today()
        if role not in policy.AD_PRICES or u['plan'] not in policy.PLANS:
            return render('<h1>광고센터</h1><section>회원 유형 또는 이용 등급 확인이 필요합니다. <a href="/support?topic=payment">1:1 문의</a></section>'),409
        if request.method=='GET' or request.form.get('action')!='cancel':
            try:
                with db() as c:cat=accounts.ad_category(c,u,request.form.get('category',cat) if request.method=='POST' else cat)
            except ValueError as e:return render('<h1>광고센터</h1><section>{{error}} <a href="/account">회원정보 등록</a></section>',error=str(e)),400
        if cat not in policy.CATEGORIES:abort(400)
        try:
            starts=date.fromisoformat(starts).isoformat();date.fromisoformat(starts)+timedelta(days=max(policy.AD_PRICES[role]))
        except (ValueError,OverflowError):abort(400)
        if request.method=='POST':
            action=request.form.get('action')
            if action=='checkout':
                if not enabled:return render('<h1>광고센터</h1><section>온라인 결제 준비 중입니다. <a href="/ads">광고센터 돌아가기</a></section>'),503
                try:
                    with db() as c:location=checkout.ad_checkout(c,uid,request.form.get('role',''),request.form.get('plan',''),accounts.ad_category(c,s.lock_user(c,uid),cat),number('days'),day('starts',s.today()))
                    return redirect(location,303)
                except ValueError as e:return render('<h1>광고 신청 확인</h1><section>{{error}} <p><a href="/ads">광고센터</a> · <a href="/profile?next=/ads">프로필 관리</a> · <a href="/support?topic=payment">결제 문의</a></p></section>',error=str(e)),400
            if action=='cancel':
                def cancel(c):
                    s.lock_user(c,uid)
                    r=s.one(c,'SELECT * FROM v05_ads WHERE id=? AND uid=?',(number('id'),uid))
                    if not r:raise ValueError('취소할 수 없는 광고')
                    s.ad_lock(c,r['role'],r['category']);r=s.one(c,'SELECT * FROM v05_ads WHERE id=? AND uid=?',(r['id'],uid))
                    if not r or r['status']!='pending' or r['paid_at']:raise ValueError('결제된 광고는 환불 문의를 이용하세요')
                    c.execute("UPDATE v05_ads SET status='stopped' WHERE id=? AND uid=? AND status='pending'",(r['id'],uid))
                result=perform(cancel)
            else:result=perform(lambda c:s.request_ad(c,uid,accounts.ad_category(c,s.lock_user(c,uid),cat),number('days'),day('starts',s.today())))
            return result if isinstance(result,tuple) else redirect('/ads')
        with db() as c:
            offers=[{'days':d,'base':p,'price':policy.ad_price(role,d,u['plan']),'normal':policy.AD_DAILY[role]*d,'available':s.available(c,role,cat,starts,(date.fromisoformat(starts)+timedelta(days=d)).isoformat())} for d,p in policy.AD_PRICES[role].items()]
            rows=c.execute('SELECT * FROM v05_ads WHERE uid=? ORDER BY id DESC',(uid,)).fetchall()
            receipts=c.execute('SELECT r.aid,p.merchant,p.amount,p.refunded FROM rl_payments p JOIN rl_ad_refs r ON r.ref=p.ref JOIN v05_ads a ON a.id=r.aid WHERE a.uid=? ORDER BY p.merchant',(uid,)).fetchall()
        paid={r['aid']:r for r in receipts}
        return render('''<h1>광고센터</h1><p><a class="btn light" href="/ads/creative">홍보 카드 꾸미기</a></p><p>카테고리별 최대 {{slots}}자리 · {{u.plan}} 추가 할인 {{discount}}% · 일회성 결제</p>
        <p><a href="/billing">결제 내역</a> · <a href="https://www.groble.im/manage/purchase" target="_blank" rel="noopener noreferrer">그로블 주문조회</a> · <a href="/refund-policy">결제·환불 안내</a> · <a href="/support?topic=payment">1:1 결제 문의</a></p>
        {% if not enabled %}<section>온라인 결제 준비 중입니다. 기존 신청 내역은 확인할 수 있습니다.</section>{% endif %}
        {% if not u.public %}<section>광고를 신청하려면 <a class="btn" href="/profile?next=/ads">공개 프로필 설정</a>이 필요합니다. 가격 및 잔여 자리는 먼저 확인할 수 있습니다.</section>{% endif %}
        <section><form method="get">{% if u.role=="reviewer" %}<label>카테고리<select name="category">{% for c in cats %}<option {% if c==cat %}selected{% endif %}>{{c}}</option>{% endfor %}</select></label>{% else %}<p>등록 업종: {{cat}} · 자동 적용</p>{% endif %}<label>광고 시작일<input type="date" name="starts" min="{{today}}" value="{{starts}}"></label><button>잔여 자리 확인</button></form></section>
        <div class="v12-phone"><small>✦ 체험단 설계소</small><div class="phone-ad"><small>광고 · 추천</small><h3>{{u.name}}</h3><p>{{cat}} · {{u.plan}}</p></div></div><div class="grid">{% for o in offers %}<section class="v11-ad"><h2>{{o.days}}일 광고</h2><p>정상가 {{"{:,}".format(o.normal)}}원</p><h3>{{"{:,}".format(o.price)}}원</h3><p>잔여 {{o.available}}자리</p><form method="get" action="/ads/preview"><input type="hidden" name="category" value="{{cat}}"><input type="hidden" name="starts" value="{{starts}}"><input type="hidden" name="days" value="{{o.days}}"><button class="light">광고 노출 미리보기</button></form>
        <form method="post">'''+F+'''<input type="hidden" name="action" value="checkout"><input type="hidden" name="role" value="{{u.role}}"><input type="hidden" name="plan" value="{{u.plan}}"><input type="hidden" name="category" value="{{cat}}"><input type="hidden" name="starts" value="{{starts}}"><input type="hidden" name="days" value="{{o.days}}"><button {% if not enabled or not u.public or not o.available or starts<today %}disabled{% endif %}>{{"광고 신청 및 결제" if enabled and u.public and o.available and starts>=today else "신청 불가"}}</button></form></section>{% endfor %}</div>
        <section><h2>내 광고 내역</h2>{% for a in rows %}<section><p>{{a.category}} · {{a.days}}일 · {{"{:,}".format(a.price)}}원 · {{a.starts}} ~ {{a.ends}} (종료일 제외) · {{"기간 종료" if a.ends<=today else labels.get(a.status,a.status)}} · 노출 {{a.impressions}} · 클릭 {{a.clicks}} · CTR {{"%.1f"|format(100*a.clicks/a.impressions if a.impressions else 0)}}%</p>
        {% if paid.get(a.id) %}<p>결제 {{"{:,}".format(paid[a.id].amount)}}원 · 환불 {{"{:,}".format(paid[a.id].refunded)}}원 · 결제번호 {{paid[a.id].merchant}}</p>{% endif %}
        {% if a.status=="pending" and not a.paid_at %}{% if enabled and u.public and a.starts>=today and u.plan==a.plan and u.role==a.role %}<form method="post" action="/billing/ad-checkout">'''+F+'''<input type="hidden" name="id" value="{{a.id}}"><button>광고 결제창 다시 열기</button></form>{% else %}<p>결제 준비 상태, 시작일 또는 회원 등급을 확인하세요.</p>{% endif %}<form method="post">'''+F+'''<input type="hidden" name="id" value="{{a.id}}"><button name="action" value="cancel">미결제 신청 취소</button></form><small>이미 결제했다면 취소 대신 문의를 이용하세요.</small>{% endif %}<p><a href="/support?topic=payment">결제·환불 문의</a></p></section>{% else %}광고 신청 내역이 없습니다.{% endfor %}</section>''',u=u,offers=offers,rows=rows,paid=paid,cat=cat,starts=starts,today=s.today(),enabled=enabled,slots=policy.AD_SLOTS[role],discount=policy.DISCOUNTS[u['plan']],labels={'pending':'미결제 / 확인 대기','active':'승인 / 기간 내 집행','stopped':'중지','rejected':'거절'})
    @app.get('/ads/preview')
    def v111_ad_preview():
        u=require();category=request.args.get('category','');starts=request.args.get('starts','');days=request.args.get('days',type=int)
        try:
            with db() as c:
                info=v111_ads.preview(c,u,accounts.ad_category(c,u,category),starts,days)
                sample=content130.enrich_ads(c,[dict(uid=u['id'],id=0,name=u['name'],category=info['category'])])[0]
        except ValueError as e:return render('<h1>광고 미리보기</h1><section>{{error}} <a href="/ads">광고센터로 돌아가기</a></section>',error=str(e)),400
        return render('''<h1>광고 노출 미리보기</h1><p>실제 광고 위치와 회원별 요금을 미리 확인하세요. 미리보기는 신청·결제·노출 집계에 영향을 주지 않습니다.</p><section><h2>예상 노출 위치</h2><div class="v12-phone"><small>✦ 체험단 설계소</small>{% for location in info.locations %}<div class="phone-ad"><small>{{location}}</small><h3>{{'홍보 리뷰어' if info.role=='reviewer' else '홍보 광고주'}} · 광고</h3><article class="v130-ad-card">{% if sample.image %}<img src="{{sample.image}}" alt="" referrerpolicy="no-referrer">{% else %}<div class="v130-ad-art">✦</div>{% endif %}<div class="v130-ad-copy"><small>AD · 유료 홍보</small><h3>{{sample.business or sample.name}}</h3><p>{{info.category}} · 미리보기</p>{% if sample.bio %}<p>{{sample.bio}}</p>{% endif %}</div></article></div>{% endfor %}</div><p>실제 광고는 해당 분야 선택 시 공개 프로필 소개와 대표 이미지가 포함된 카드로 노출됩니다. 이미지가 없으면 브랜드 심볼을 표시합니다.</p></section><div class="grid"><section>집행 기간<h3>{{info.days}}일</h3><p>{{info.starts}} ~ {{info.last}} (마지막 노출일)</p></section><section>신청 가능 자리<h3>{{info.available}} / {{info.slots}}</h3><p>현재 조회 기준이며 결제 신청 때 다시 확인합니다.</p></section><section>최종 결제 금액<h3>{{'{:,}'.format(info.price)}}원</h3><p>{{info.plan}} 할인 {{'{:,}'.format(info.saving)}}원</p></section></div>{% if not info.public %}<section>공개 프로필 설정이 필요합니다. <a href="/profile?next=/ads">프로필 관리</a></section>{% endif %}<form method="get" action="/ads"><input type="hidden" name="category" value="{{info.category}}"><input type="hidden" name="starts" value="{{info.starts}}"><button>광고 상품 선택으로 돌아가기</button></form>''',info=info,sample=sample)
    @app.get('/ads/<int:aid>/visit')
    def v05_ad_visit(aid):
        with db() as c:
            a=s.one(c,"SELECT a.* FROM v05_ads a JOIN users u ON u.id=a.uid WHERE a.id=? AND a.status='active' AND a.starts<=? AND a.ends>? AND u.public=1",(aid,s.today(),s.today()))
            if not a:abort(404)
            c.execute('UPDATE v05_ads SET clicks=clicks+1 WHERE id=?',(aid,))
        return redirect(('/reviewer/' if a['role']=='reviewer' else '/advertiser/')+str(a['uid']))
    @app.route('/admin/ads',methods=['GET','POST'])
    def v05_admin_ads():
        admin()
        if request.method=='POST':
            if request.form.get('status')=='active' and request.form.get('payment_confirmed')!='1':abort(400)
            result=perform(lambda c:s.change_ad(c,number('id'),text('status',True)))
            return result if isinstance(result,tuple) else redirect('/admin/ads')
        with db() as c:
            rows=c.execute('SELECT a.*,u.name FROM v05_ads a JOIN users u ON u.id=a.uid ORDER BY a.id DESC').fetchall()
            sales=c.execute("SELECT role,days,COUNT(*) AS n,SUM(price) AS total FROM v05_ads WHERE paid_at<>'' GROUP BY role,days ORDER BY role,days").fetchall()
        return render('<h1>관리자 광고 관리</h1><p>웹훅 결제 확인 또는 관리자 확인으로 광고를 집행합니다. <a href="/admin/payment-events">결제·환불 원장</a> · <a href="/admin/support">회원 결제 문의</a></p><section><h2>상품별 결제 확인 금액</h2><p>기존 광고 승인 기준 · 환불 차감 금액은 결제 원장을 확인하세요.</p>{% for x in sales %}<p>{{"리뷰어" if x.role=="reviewer" else "광고주"}} {{x.days}}일 · {{x.n}}건 · {{"{:,}".format(x.total)}}원</p>{% else %}확인된 결제 내역이 없습니다.{% endfor %}</section>{% for a in rows %}<section><b>{{a.name}} · {{a.category}} · {{a.role}}</b><p>{{a.starts}} ~ {{a.ends}} · {{a.price}}원 · {{a.status}} · 노출 {{a.impressions}} / 클릭 {{a.clicks}}</p>{% if a.status in ["pending","active"] %}<form method="post">'+F+'<input type="hidden" name="id" value="{{a.id}}">{% if a.status=="pending" %}<label><input type="checkbox" name="payment_confirmed" value="1">결제 확인</label><button name="status" value="active">승인·집행</button><button name="status" value="rejected">거절</button>{% endif %}<button name="status" value="stopped">중지</button></form>{% endif %}</section>{% else %}<section>광고 신청이 없습니다.</section>{% endfor %}',rows=rows,sales=sales)
    @app.route('/admin/members',methods=['GET','POST'])
    def v05_admin_members():
        admin()
        if request.method=='POST':
            plan=text('plan',True)
            if plan not in policy.PLANS:abort(400)
            with db() as c:
                uid=number('uid')
                target=s.one(c,'SELECT * FROM users WHERE id=?',(uid,))
                if not target:abort(404)
                if members121.owner(target,admin_allowed) and plan!='PREMIUM':abort(400)
                members121.set_grant(c,uid,plan)
            return redirect('/admin/members?updated=1')
        q=request.args.get('q','').strip()[:100].lower()
        with db() as c:
            rows=[dict(r) for r in c.execute("SELECT u.id,u.email,u.name,u.role,u.plan,m.plan AS manual_plan,p.plan AS paid_plan,p.expires FROM users u LEFT JOIN rl_manual_plans m ON m.uid=u.id LEFT JOIN v07_subscriptions p ON p.uid=u.id ORDER BY u.id DESC").fetchall()]
        for r in rows:r['owner']=members121.owner(r,admin_allowed)
        rows=[r for r in rows if not q or q in (r['name']+' '+r['email']).lower()]
        return render('''<h1>관리자 회원 요금제 관리</h1><section><p>관리자 부여 등급은 무료 권한입니다. 실제 결제 및 구독 기록은 변경하지 않습니다. 유효한 유료 구독보다 낮은 등급을 부여해도 구독 종료 전에는 기존 혜택을 유지합니다.</p><form class="v141-inline" method="get"><input name="q" value="{{q}}" placeholder="이름 또는 이메일 검색"><button>검색</button><a href="/admin/members">초기화</a></form>{% if request.args.get('updated')=='1' %}<p role="status">회원 권한 변경 완료</p>{% endif %}<p>검색 결과 {{rows|length}}명</p></section>{% for u in rows %}<section><h3>{{u.name}} {% if u.owner %}<span class="admin-mark">ADMIN</span>{% endif %}</h3><p>{{u.email}} · {{'리뷰어' if u.role=='reviewer' else '광고주'}}</p><div class="grid"><div>현재 이용 등급 <b>{{u.plan}}</b></div><div>관리자 부여 <b>{{u.manual_plan or '없음'}}</b></div><div>유료 구독 <b>{{u.paid_plan or '없음'}}</b> {{u.expires or ''}}</div></div>{% if u.owner %}<p>운영자 PREMIUM 권한 유지</p>{% else %}<form method="post">'''+F+'''<input type="hidden" name="uid" value="{{u.id}}"><label>부여할 등급<select name="plan">{% for p in plans %}<option {% if p==(u.manual_plan or 'FREE') %}selected{% endif %}>{{p}}</option>{% endfor %}</select></label><button>권한 변경</button></form>{% endif %}</section>{% else %}<section>검색 결과가 없습니다.</section>{% endfor %}''',rows=rows,plans=policy.PLANS,q=q)
