"""V0.6 web views using the existing session, CSRF, layout and database."""
from external_query import ACTIVE_SOURCE
from datetime import date,timedelta
import calendar
from flask import request,redirect,abort
import v05_policy as p
import v05_store as s
import v06_store as v
from v05_routes import F,text,number,url,day

BANNER='''<section style="background:linear-gradient(110deg,#fff4db,#fce9e8,#e4ddf7)"><small>KEYWORD LAB · 키워드 설계소</small><h2>정성껏 작성한 리뷰, 검색 노출까지 준비하셨나요?</h2><p>리뷰 등록 전 SEO 원고 진단, 키워드 분석, 콘텐츠 기획으로 완성도를 높여보세요.</p><a class="btn" target="_blank" rel="noopener noreferrer" href="https://keyword-lab.onrender.com/">키워드 설계소 이용하기</a></section>'''
ITEMS={'keyword':'관심 키워드','template':'제안서 템플릿','package_reviewer':'리뷰어 서비스 패키지','package_advertiser':'광고주 캠페인 패키지'}

def install(app,db,page,require,user):
    import os
    with db() as c:v.migrate(c,bool(os.environ.get('DATABASE_URL')))
    def render(body,**kw):return page(body,labels=v.LABELS,**kw)
    def perform(fn,target):
        try:
            with db() as c:result=fn(c)
        except ValueError as exc:return page('<section>{{error}}</section>',error=str(exc)),400
        return redirect(target(result) if callable(target) else target)
    def paid(role=None):
        u=require(role)
        if not p.paid(u['plan']):abort(403)
        return u
    @app.get('/collaboration')
    def v06_home():
        u=require()
        return render('''<h1>협업 센터</h1><section><p>직접 제안부터 캠페인 완료까지 한곳에서 관리하세요.</p><div class="v06-links"><a class="btn" href="/collaboration/offers">받은·보낸 제안</a><a class="btn light" href="/collaboration/jobs">캠페인 관리</a><a class="btn light" href="/collaboration/calendar">일정 캘린더</a><a class="btn light" href="/collaboration/discover">맞춤 추천</a>{% if u.plan!='FREE' %}<a class="btn light" href="/collaboration/alerts">맞춤 알림</a><a class="btn light" href="/collaboration/items">패키지·템플릿 관리</a>{% endif %}{% if u.role=='advertiser' or u.plan=='PREMIUM' %}<a class="btn light" href="/collaboration/history">재협업 관리</a>{% endif %}</div></section>''',u=u)
    @app.route('/collaboration/offers',methods=['GET','POST'])
    def v06_offers():
        u=require();uid=u['id']
        if request.method=='POST':
            if request.form.get('action') in ('수락','거절','취소'):
                return perform(lambda c:v.decide_offer(c,uid,number('pid'),request.form['action']),lambda j:'/collaboration/jobs/'+str(j) if j else '/collaboration/offers')
            try:ids=[int(x) for x in request.form.getlist('receiver')]
            except ValueError:abort(400)
            return perform(lambda c:v.offer(c,uid,ids,text('title',True,200),text('message',True),number('reward'),day('due',s.today()),text('conditions'),number('cid') or None),'/collaboration/offers')
        with db() as c:
            rows=c.execute('SELECT p.*,t.title,t.reward,t.due,t.conditions,a.name AS sender_name,b.name AS receiver_name FROM proposals p JOIN users a ON a.id=p.sender JOIN users b ON b.id=p.receiver LEFT JOIN v06_offer_terms t ON t.pid=p.id WHERE p.sender=? OR p.receiver=? ORDER BY p.id DESC',(uid,uid)).fetchall()
        direction=request.args.get('direction','');state=request.args.get('state','');q=request.args.get('q','')[:200].strip()
        incoming=sum(r['receiver']==uid and r['status']=='대기' for r in rows);outgoing=sum(r['sender']==uid and r['status']=='대기' for r in rows)
        rows=[r for r in rows if (direction!='in' or r['receiver']==uid) and (direction!='out' or r['sender']==uid) and (state not in ('대기','수락','거절','취소') or r['status']==state) and (not q or q.casefold() in ' '.join(str(r[k] or '') for k in ('title','sender_name','receiver_name')).casefold())]
        return render('''<h1>받은·보낸 제안</h1><div class="v11-stats"><section>받은 대기 제안<strong>{{incoming}}건</strong></section><section>보낸 대기 제안<strong>{{outgoing}}건</strong></section></div><section><form class="v06-inline"><label>제안 제목·상대<input name="q" value="{{q}}"></label><label>방향<select name="direction">{% for k,l in [('','전체'),('in','받은 제안'),('out','보낸 제안')] %}<option value="{{k}}" {% if direction==k %}selected{% endif %}>{{l}}</option>{% endfor %}</select></label><label>상태<select name="state"><option value="">전체</option>{% for k in ['대기','수락','거절','취소'] %}<option {% if state==k %}selected{% endif %}>{{k}}</option>{% endfor %}</select></label><button>검색</button><a href="/collaboration/offers">초기화</a></form></section><a class="btn" href="/collaboration/discover">협업 대상 찾기</a>{% for r in rows %}<section><h2>{{r.title or '기존 협업 제안'}}</h2><p>{{'보낸 제안' if r.sender==uid else '받은 제안'}} · {{r.receiver_name if r.sender==uid else r.sender_name}} · {{r.status}}</p><p style="white-space:pre-wrap">{{r.message}}</p>{% if r.reward is not none %}<p>원고료 {{r.reward}}원 · 제출일 {{r.due}} · {{r.conditions}}</p>{% endif %}{% if r.status=='대기' %}<form method="post">'''+F+'''<input type="hidden" name="pid" value="{{r.id}}">{% if r.receiver==uid %}<button name="action" value="수락">수락</button><button name="action" value="거절">거절</button>{% else %}<button name="action" value="취소">취소</button>{% endif %}</form>{% endif %}</section>{% else %}<section>제안 내역이 없습니다.</section>{% endfor %}''',rows=rows,uid=uid,direction=direction,state=state,q=q,incoming=incoming,outgoing=outgoing)
    @app.get('/collaboration/offer/<int:target>')
    def v06_offer_form(target):
        u=require()
        if u['role']=='reviewer' and not p.paid(u['plan']):abort(403)
        with db() as c:
            r=s.one(c,'SELECT id,name,role,plan FROM users WHERE id=? AND public=1',(target,))
            r=s.promo160.member(c,r)
            if not r or r['role']==u['role'] or (r['role']=='reviewer' and not p.paid(r['plan'])):abort(404)
            templates=c.execute("SELECT * FROM v06_items WHERE uid=? AND kind='template' ORDER BY id DESC",(u['id'],)).fetchall() if p.paid(u['plan']) else []
            template=next((x for x in templates if x['id']==request.args.get('template',type=int)),None)
            packages=c.execute("SELECT * FROM v06_items WHERE uid=? AND kind=? ORDER BY id DESC",(target,'package_'+r['role'])).fetchall()
            package=next((x for x in packages if x['id']==request.args.get('package',type=int)),None)
        return render('''<h1>{{r.name}}님에게 협업 제안</h1>{% if templates or packages %}<section><form class="v06-inline"><select name="template"><option value="">내 제안서 템플릿</option>{% for t in templates %}<option value="{{t.id}}">{{t.title}}</option>{% endfor %}</select><select name="package"><option value="">상대방 서비스 패키지</option>{% for t in packages %}<option value="{{t.id}}">{{t.title}} · {{t.reward}}원</option>{% endfor %}</select><button>불러오기</button></form></section>{% endif %}<section><form method="post" action="/collaboration/offers" class="v06-form">'''+F+'''<input type="hidden" name="receiver" value="{{r.id}}"><label>협업 제목<input name="title" required value="{{package.title if package else (template.title if template else '')}}"></label><label>원고료 (직접 지급)<input name="reward" type="number" min="0" value="{{package.reward if package else 0}}"></label><label>콘텐츠 제출일<input name="due" type="date" min="{{today}}" value="{{due}}" required></label><label>제안 내용<textarea name="message" required>{{template.body if template else ''}}</textarea></label><label>작업 조건<textarea name="conditions">{{package.body if package else ''}}</textarea></label><button>협업 제안 보내기</button></form></section>''',r=r,templates=templates,packages=packages,template=template,package=package,today=s.today(),due=(date.fromisoformat(s.today())+timedelta(days=14)).isoformat())
    def match(cid):
        u=require('advertiser')
        with db() as c:
            r=s.one(c,'SELECT * FROM campaigns WHERE id=? AND owner=?',(cid,u['id']))
            if not r:abort(404)
            import lab18
            rows=lab18.rank(c,v.recommendations(c,r),r)
        if request.method=='POST':
            try:ids=[int(x) for x in request.form.getlist('receiver')]
            except ValueError:abort(400)
            return perform(lambda c:v.offer(c,u['id'],ids,r['title'],text('message',True),r['reward'],day('due',(date.fromisoformat(s.today())+timedelta(days=14)).isoformat()),text('conditions'),cid),'/collaboration/offers')
        return render('''<h1>추천 리뷰어</h1><p>{{r.title}} · 조건 일치 점수 (선정 확률이 아닙니다)</p><section><form method="post" class="v06-form">'''+F+'''{% for x in rows %}<div class="v06-option"><label><input type="checkbox" name="receiver" value="{{x.id}}"> <a href="/reviewer/{{x.id}}">{{x.name}}</a> · {{x.plan}}{% if u.plan!='FREE' %} · 적합도 {{x.score if x.score is not none else '미확인'}}{% if x.score is not none %}%{% endif %}{% endif %}</label>{% if u.plan=='PREMIUM' %}<p>{% for k,ok,w in x.checks %}{{k}}: {{'일치' if ok else '미일치 또는 미확인'}}　{% endfor %}</p>{% endif %}</div>{% else %}<p>공개 리뷰어가 없습니다.</p>{% endfor %}<p>한 번에 최대 {{batch}}명에게 제안할 수 있습니다.</p><label>제출일<input type="date" name="due" value="{{due}}" required></label><label>제안 내용<textarea name="message" required></textarea></label><label>작업 조건<textarea name="conditions"></textarea></label><button>선택한 리뷰어에게 제안</button></form></section>''',r=r,rows=rows,u=u,batch=(1,10,30)[p.tier(u['plan'])],due=(date.fromisoformat(s.today())+timedelta(days=14)).isoformat())
    app.view_functions['match']=match
    @app.get('/collaboration/discover')
    def v06_discover():
        u=require();uid=u['id'];cat=request.args.get('category','');region=request.args.get('region','');channel=request.args.get('channel','');q=request.args.get('q','').strip().lower();mode=request.args.get('mode','')
        if mode in ('new','top') and (u['role']!='advertiser' or not p.paid(u['plan'])):abort(403)
        if u['role']=='reviewer' and not p.paid(u['plan']):return redirect('/advertiser')
        if u['role']=='advertiser' and u['plan']=='FREE' and (region or channel or mode):abort(403)
        min_visitors=request.args.get('min_visitors',0,type=int);min_completed=request.args.get('min_completed',0,type=int)
        if min_visitors<0 or min_completed<0:abort(400)
        if (min_visitors or min_completed) and (u['role']!='advertiser' or not p.paid(u['plan'])):abort(403)
        if min_completed and not p.premium(u['plan']):abort(403)
        with db() as c:
            me=v.data(c,uid);rows=[]
            for r in c.execute('SELECT id FROM users WHERE role=? AND public=1 ORDER BY id DESC',('reviewer' if u['role']=='advertiser' else 'advertiser',)).fetchall():
                d=v.data(c,r['id']);d['stats']=v.stats(c,d['id'])
                if d['role']=='reviewer' and not p.paid(d['plan']):continue
                if cat and cat not in d['topics'] or region and region!=d['region'] or channel and channel not in d['channels'] or q and q not in (d['name']+' '+' '.join(d['topics'])).lower():continue
                if (d['visitors'] or 0)<min_visitors or d['stats']['completed']<min_completed:continue
                if mode=='top' and (d['stats']['completed']<3 or (d['stats']['rating'] or 0)<4):continue
                d['overlap']=len(set(me['topics'])&set(d['topics']));rows.append(d)
            if mode!='new':rows.sort(key=lambda x:(-x['overlap'],-p.tier(x['plan']),-x['stats']['completed'],x['id']))
            campaigns=[]; external=[]
            if u['role']=='reviewer':
                for r in c.execute('SELECT c.*,m.opens,m.closes,m.status FROM campaigns c LEFT JOIN v05_campaigns m ON m.cid=c.id').fetchall():
                    if r['status'] and not (r['status']=='open' and r['opens']<=s.today()<=r['closes']):continue
                    d=dict(r);d['score'],d['checks']=v.score(me,d);campaigns.append(d)
                campaigns.sort(key=lambda x:-(x['score'] if x['score'] is not None else -1))
                for r in c.execute('SELECT title,url,source,deadline,region,channel,fee FROM external_campaigns WHERE '+ACTIVE_SOURCE+' AND hidden=0 AND deadline>=? ORDER BY deadline',(s.today(),)).fetchall():
                    d=dict(r); d['score'],d['checks']=v.score(me,{'region':d['region'],'channel':d['channel'],'reward':d['fee']});external.append(d)
                external=[x for x in external if x['score'] is not None and x['score']>0];external.sort(key=lambda x:-x['score'])
        return render('''<h1>맞춤 협업 추천</h1><section><form class="v06-inline"><input name="q" value="{{q}}" placeholder="이름 검색"><select name="category"><option value="">전체 분야</option>{% for c in cats %}<option {% if c==cat %}selected{% endif %}>{{c}}</option>{% endfor %}</select>{% if u.plan!='FREE' %}<input name="region" value="{{region}}" placeholder="지역"><select name="channel"><option value="">전체 채널</option>{% for c in channels %}<option {% if c==channel %}selected{% endif %}>{{c}}</option>{% endfor %}</select>{% if u.role=='advertiser' %}<select name="mode"><option value="">맞춤순</option><option value="new" {% if mode=='new' %}selected{% endif %}>최근 가입순</option><option value="top" {% if mode=='top' %}selected{% endif %}>우수 리뷰어</option></select><input type="number" name="min_visitors" min="0" value="{{min_visitors}}" placeholder="최소 방문자" aria-label="최소 방문자">{% if u.plan=='PREMIUM' %}<input type="number" name="min_completed" min="0" value="{{min_completed}}" aria-label="최소 완료 캠페인">{% endif %}{% endif %}{% endif %}<button>검색</button></form></section>{% if u.role=='advertiser' and u.plan!='FREE' %}<form action="/collaboration/compare" method="get">{% endif %}<div class="grid">{% for r in rows %}<section><h3><a href="/{{r.role}}/{{r.id}}">{{r.name}}</a></h3><p>{{r.topics|join(' · ')}} · {{r.region}} · {{r.plan}}</p><p>완료 {{r.stats.completed}}건 · 평가 {{r.stats.rating if r.stats.rating is not none else '없음'}}</p><a href="/collaboration/offer/{{r.id}}">협업 제안</a>{% if u.role=='advertiser' and u.plan!='FREE' %}<label><input type="checkbox" name="id" value="{{r.id}}">비교 대상</label>{% endif %}</section>{% else %}<section>조건에 맞는 대상이 없습니다.</section>{% endfor %}</div>{% if u.role=='advertiser' and u.plan!='FREE' %}<button>선택한 리뷰어 비교</button></form>{% endif %}{% if u.role=='reviewer' %}<h2>맞춤 체험단 적합도</h2><p><a href="/collaboration/items">희망 원고료 및 관심 조건 설정</a></p>{% for r in campaigns %}<section><a href="/campaign/{{r.id}}">{{r.title}}</a> · {{r.score if r.score is not none else '미확인'}}{% if r.score is not none %}%{% endif %}{% if u.plan=='PREMIUM' %}<p>{% for k,ok,w in r.checks %}{{k}}: {{'일치' if ok else '미일치 또는 미확인'}}　{% endfor %}</p>{% endif %}</section>{% endfor %}<h2>외부 체험단 추천</h2><p>확인된 채널·지역·원고료 정보에 한하여 분석합니다.</p>{% for r in external[:100] %}<section><a href="{{r.url}}" rel="noopener noreferrer">{{r.title}}</a> · {{r.source}} · {{r.score}}%{% if u.plan=='PREMIUM' %}<p>{% for k,ok,w in r.checks %}{{k}}: {{'일치' if ok else '미일치 또는 미확인'}}　{% endfor %}</p>{% endif %}</section>{% else %}<p>일치하는 확인된 외부 공고가 없습니다.</p>{% endfor %}<p>조건 일치 점수이며 선정 확률이 아닙니다.</p>{% endif %}{% if mode=='top' %}<p>우수 리뷰어 기준: 완료 3건 이상, 평균 평가 4점 이상.</p>{% endif %}''',u=u,rows=rows,campaigns=campaigns,external=external,min_visitors=min_visitors,min_completed=min_completed,cats=p.CATEGORIES,channels=p.CHANNELS,q=q,cat=cat,region=region,channel=channel,mode=mode)
    @app.get('/collaboration/compare')
    def v06_compare():
        u=paid('advertiser')
        try:ids=list(dict.fromkeys(int(x) for x in request.args.getlist('id')))
        except ValueError:abort(400)
        if not 1<=len(ids)<=(3 if u['plan']=='PRO' else 10):abort(400)
        cid=request.args.get('cid',type=int)
        with db() as c:
            choices=c.execute('SELECT id,title FROM campaigns WHERE owner=? ORDER BY id DESC',(u['id'],)).fetchall()
            campaign=s.one(c,'SELECT * FROM campaigns WHERE id=? AND owner=?',(cid,u['id'])) if cid else None
            if cid and not campaign:abort(404)
            rows=[]
            for i in ids:
                r=s.one(c,"SELECT id FROM users WHERE id=? AND role='reviewer' AND public=1",(i,))
                if not r:abort(404)
                d=v.data(c,i);d['stats']=v.stats(c,i)
                if campaign:d['score'],d['checks']=v.score(d,campaign)
                rows.append(d)
        return render('''<h1>리뷰어 비교 분석</h1><section><form class="v06-inline">{% for i in ids %}<input type="hidden" name="id" value="{{i}}">{% endfor %}<select name="cid"><option value="">공고 선택 (선택 사항)</option>{% for c in choices %}<option value="{{c.id}}" {% if c.id==cid %}selected{% endif %}>{{c.title}}</option>{% endfor %}</select><button>공고 적합도 비교</button></form></section><section style="overflow:auto"><table><tr><th>항목</th>{% for r in rows %}<th><a href="/reviewer/{{r.id}}">{{r.name}}</a></th>{% endfor %}</tr>{% for label,key in [('분야','topics'),('채널','channels'),('지역','region'),('일 방문자 (자기 신고)','visitors')] %}<tr><th>{{label}}</th>{% for r in rows %}<td>{{r[key]|join(' · ') if key in ['topics','channels'] else r[key]}}</td>{% endfor %}</tr>{% endfor %}<tr><th>채널별 팔로워 (자기 신고)</th>{% for r in rows %}<td>{% for ch,n in r.followers %}{{ch}} {{n}}명<br>{% else %}미등록{% endfor %}</td>{% endfor %}</tr><tr><th>완료 캠페인</th>{% for r in rows %}<td>{{r.stats.completed}}</td>{% endfor %}</tr><tr><th>평균 평가</th>{% for r in rows %}<td>{{r.stats.rating if r.stats.rating is not none else '평가 없음'}}</td>{% endfor %}</tr>{% if campaign %}<tr><th>공고 조건 일치 점수</th>{% for r in rows %}<td>{{r.score if r.score is not none else '미확인'}}{% if r.score is not none %}%{% endif %}{% if u.plan=='PREMIUM' %}{% for k,ok,w in r.checks %}<br>{{k}}: {{'일치' if ok else '미일치 또는 미확인'}}{% endfor %}{% endif %}</td>{% endfor %}</tr>{% endif %}{% if u.plan=='PREMIUM' %}<tr><th>전체 협업 및 평가 수</th>{% for r in rows %}<td>{{r.stats.total}}건 / {{r.stats.ratings}}건</td>{% endfor %}</tr>{% endif %}</table></section><p>조건 일치 점수는 선정 확률이 아닙니다.</p>''',rows=rows,u=u,ids=ids,cid=cid,choices=choices,campaign=campaign)
    @app.get('/collaboration/jobs')
    def v06_jobs():
        u=require();uid=u['id']
        with db() as c:
            v.sync_applications(c,uid);rows=c.execute('SELECT * FROM v06_jobs WHERE advertiser=? OR reviewer=? ORDER BY id DESC',(uid,uid)).fetchall()
        return render('''<h1>캠페인 진행 관리</h1><a href="/collaboration/calendar">일정 캘린더</a>{% for j in rows %}<section><h2><a href="/collaboration/jobs/{{j.id}}">{{j.title}}</a></h2><p>{{labels[j.status]}} · 원고료 {{j.reward}}원 · 제출일 {{j.due or '미정'}}</p></section>{% else %}<section>확정된 협업이 없습니다.</section>{% endfor %}''',rows=rows)
    @app.route('/collaboration/jobs/<int:jid>',methods=['GET','POST'])
    def v06_job(jid):
        u=require();uid=u['id']
        with db() as c:
            v.sync_applications(c,uid)
            try:j=v.job(c,uid,jid)
            except ValueError:abort(404)
        if request.method=='POST':
            action=text('action',True,40)
            if action=='rate':return perform(lambda c:v.rate(c,uid,jid,number('stars'),text('note')),'/collaboration/jobs/'+str(jid))
            args={'title':text('title',n=200),'note':text('note'),'mid':number('mid'),'done':request.form.get('done')=='1'}
            if action=='submit':args['url']=url(request.form.get('url'))
            if action=='due':args['due']=day('due',s.today())
            return perform(lambda c:v.change_job(c,uid,jid,action,**args),'/collaboration/jobs/'+str(jid))
        with db() as c:
            missions=c.execute('SELECT * FROM v06_missions WHERE jid=? ORDER BY id',(jid,)).fetchall();submissions=c.execute('SELECT * FROM v06_submissions WHERE jid=? ORDER BY id DESC',(jid,)).fetchall();events=c.execute('SELECT * FROM v06_events WHERE jid=? ORDER BY id DESC',(jid,)).fetchall();ratings=c.execute('SELECT * FROM v06_ratings WHERE jid=?',(jid,)).fetchall();other=s.one(c,'SELECT id,name FROM users WHERE id=?',(j['reviewer'] if uid==j['advertiser'] else j['advertiser'],))
        return render('''<h1>{{j.title}}</h1><a href="/schedule/{{j.id}}">일정 협의 및 분쟁 신고</a><section><p>{{labels[j.status]}} · 협업 상대 {{other.name}} · 원고료 {{j.reward}}원 (직접 지급)</p><p>콘텐츠 제출일: {{j.due or '미정'}}</p>{% if adv and j.status in ['working','revision'] %}<form method="post" class="v06-inline">'''+F+'''<input type="date" name="due" required><button name="action" value="due">일정 설정</button></form>{% endif %}</section><section><h2>미션 체크리스트</h2>{% for m in missions %}<p>{{'완료' if m.done else '미완료'}} · {{m.title}}</p>{% if not adv and u.plan!='FREE' and j.status in ['working','revision'] %}<form method="post">'''+F+'''<input type="hidden" name="mid" value="{{m.id}}"><input type="hidden" name="done" value="{{0 if m.done else 1}}"><button name="action" value="check">{{'미완료로 변경' if m.done else '완료 처리'}}</button></form>{% endif %}{% endfor %}{% if adv and u.plan!='FREE' and j.status in ['working','revision'] %}<form method="post" class="v06-inline">'''+F+'''<input name="title" required placeholder="미션 내용"><button name="action" value="mission">미션 추가</button></form>{% endif %}</section>{% if not adv and j.status in ['working','revision','submitted'] %}'''+BANNER+'''<section><h2>콘텐츠 제출</h2><form method="post" class="v06-form">'''+F+'''<label>제목<input name="title" required></label><label>원본 주소<input type="url" name="url" required></label><label>전달 내용<textarea name="note"></textarea></label><button name="action" value="submit">제출</button></form></section>{% endif %}<section><h2>제출 기록</h2>{% for a in submissions %}<p><a href="{{a.url}}" rel="noopener noreferrer">{{a.title}}</a> · {{a.created[:10]}}</p><p>{{a.note}}</p>{% else %}<p>아직 제출된 콘텐츠가 없습니다.</p>{% endfor %}{% if adv and j.status=='submitted' %}<form method="post" class="v06-form">'''+F+'''<textarea name="note" placeholder="수정 요청 내용"></textarea><button name="action" value="revision">수정 요청</button><button name="action" value="complete">최종 승인 및 완료</button></form>{% endif %}</section><section><h2>진행 이력</h2>{% for e in events %}<p>{{e.created[:10]}} · {{actions.get(e.action,e.action)}} · {{e.note}}</p>{% endfor %}</section>{% if j.status=='completed' %}<section><h2>상호 평가</h2>{% for r in ratings %}<p>{{'내 평가' if r.author==uid else '상대 평가'}} · {{r.stars}} / 5 · {{r.note}}</p>{% endfor %}{% if not rated %}<form method="post" class="v06-form">'''+F+'''<label>평점<select name="stars">{% for n in [5,4,3,2,1] %}<option>{{n}}</option>{% endfor %}</select></label><textarea name="note" placeholder="협업 후기"></textarea><button name="action" value="rate">평가 등록</button></form>{% endif %}</section>{% endif %}''',j=j,u=u,adv=uid==j['advertiser'],other=other,missions=missions,submissions=submissions,events=events,ratings=ratings, rated=any(r['author']==uid for r in ratings),actions={'mission':'미션 추가','check':'미션 변경','due':'일정 변경','submit':'콘텐츠 제출','revision':'수정 요청','complete':'완료'})
    @app.get('/collaboration/calendar')
    def v06_calendar():
        u=require();uid=u['id']
        with db() as c:
            v.sync_applications(c,uid);rows=c.execute("SELECT * FROM v06_jobs WHERE (advertiser=? OR reviewer=?) AND due<>'' ORDER BY due,id",(uid,uid)).fetchall()
            apps=c.execute('SELECT c.id,c.title,m.opens,m.closes FROM campaigns c JOIN v05_campaigns m ON m.cid=c.id WHERE c.owner=? OR EXISTS (SELECT 1 FROM v05_applications a WHERE a.cid=c.id AND a.reviewer=?) ORDER BY m.closes',(uid,uid)).fetchall()
        try:month=date.fromisoformat(request.args.get('month',s.today()[:7])+'-01')
        except ValueError:abort(400)
        if not 1900<=month.year<=2199:abort(400)
        next_month=(month.replace(day=28)+timedelta(days=4)).replace(day=1);prev=(month-timedelta(days=1)).replace(day=1)
        dates={}
        for r in apps:
            for key,label in [('opens','모집 시작'),('closes','모집 마감')]:dates.setdefault(r[key],[]).append((label+' · '+r['title'],'/campaign/'+str(r['id'])))
        for r in rows:dates.setdefault(r['due'],[]).append(('콘텐츠 제출 · '+r['title'],'/collaboration/jobs/'+str(r['id'])))
        weeks=[[{'day':d.day,'current':d.month==month.month,'events':dates.get(d.isoformat(),[])} for d in week] for week in calendar.Calendar().monthdatescalendar(month.year,month.month)]
        return render('''<h1>체험단 일정 캘린더</h1><section><div class="v06-inline"><a class="btn light" href="?month={{prev}}">이전 달</a><h2>{{month}}</h2><a class="btn light" href="?month={{nxt}}">다음 달</a></div><div class="v06-calendar">{% for d in ['월','화','수','목','금','토','일'] %}<b>{{d}}</b>{% endfor %}{% for week in weeks %}{% for d in week %}<div class="v06-day {{'' if d.current else 'muted'}}"><b>{{d.day}}</b>{% for label,link in d.events %}<a href="{{link}}">{{label}}</a>{% endfor %}</div>{% endfor %}{% endfor %}</div></section><section><h2>모집 일정</h2>{% for r in apps %}<p>{{r.opens}} ~ {{r.closes}} · <a href="/campaign/{{r.id}}">{{r.title}}</a></p>{% else %}<p>등록된 일정이 없습니다.</p>{% endfor %}</section><section><h2>콘텐츠 제출 일정</h2>{% for r in rows %}<p>{{r.due}} · <a href="/collaboration/jobs/{{r.id}}">{{r.title}}</a>{% if u.plan!='FREE' %} · {{labels[r.status]}}{% endif %}</p>{% else %}<p>확정된 제출 일정이 없습니다.</p>{% endfor %}</section>''',rows=rows,apps=apps,u=u,weeks=weeks,month=month.strftime('%Y-%m'),prev=prev.strftime('%Y-%m'),nxt=next_month.strftime('%Y-%m'))
    @app.route('/collaboration/items',methods=['GET','POST'])
    def v06_items():
        u=paid();uid=u['id'];kinds=['keyword','template','package_reviewer'] if u['role']=='reviewer' else ['package_advertiser']
        if request.method=='POST':
            if request.form.get('action')=='preferences':return perform(lambda c:v.save_preference(c,uid,number('minimum_reward')),'/collaboration/items')
            kind=text('kind',True,40)
            if kind not in kinds:abort(403)
            if request.form.get('action')=='delete':
                with db() as c:c.execute('DELETE FROM v06_items WHERE uid=? AND kind=? AND id=?',(uid,kind,number('id')))
                return redirect('/collaboration/items')
            if request.form.get('action')=='edit':return perform(lambda c:v.update_item(c,uid,number('id'),kind,text('title',True,200),text('body'),number('reward')),'/collaboration/items')
            return perform(lambda c:v.save_item(c,uid,kind,text('title',True,200),text('body'),number('reward')),'/collaboration/items')
        with db() as c:
            rows=c.execute('SELECT * FROM v06_items WHERE uid=? ORDER BY id DESC',(uid,)).fetchall();me=v.data(c,uid)
        return render('''<h1>패키지 및 활동 설정</h1>{% if u.role=='reviewer' %}<section><h2>맞춤 조건</h2><form method="post" class="v06-inline">'''+F+'''<label>희망 최소 현금 원고료<input name="minimum_reward" type="number" min="0" value="{{me.minimum_reward}}"></label><button name="action" value="preferences">저장</button></form></section>{% endif %}{% for k in kinds %}<section><h2>{{names[k]}}</h2><form method="post" class="v06-form">'''+F+'''<input type="hidden" name="kind" value="{{k}}"><label>이름<input name="title" required></label>{% if k!='keyword' %}<label>내용<textarea name="body"></textarea></label>{% endif %}{% if k.startswith('package') %}<label>원고료<input type="number" name="reward" min="0" value="0"></label>{% endif %}<button>등록</button></form>{% for r in rows if r.kind==k %}<form method="post" class="v06-form">'''+F+'''<input type="hidden" name="id" value="{{r.id}}"><input type="hidden" name="kind" value="{{k}}"><label>이름<input name="title" value="{{r.title}}" required></label>{% if k!='keyword' %}<textarea name="body">{{r.body}}</textarea>{% endif %}{% if k.startswith('package') %}<input type="number" name="reward" min="0" value="{{r.reward}}" aria-label="원고료">{% endif %}<div><button name="action" value="edit">수정</button><button name="action" value="delete">삭제</button></div></form>{% endfor %}</section>{% endfor %}''',kinds=kinds,rows=rows,names=ITEMS,me=me,u=u)
    @app.get('/collaboration/alerts')
    def v06_alerts():
        u=paid();uid=u['id'];until=(date.fromisoformat(s.today())+timedelta(days=3)).isoformat()
        with db() as c:
            v.sync_applications(c,uid);jobs=c.execute("SELECT * FROM v06_jobs WHERE (advertiser=? OR reviewer=?) AND status<>'completed' AND due<>'' AND due<=? ORDER BY due",(uid,uid,until)).fetchall();items=[];campaigns=[]
            if u['role']=='reviewer':
                me=v.data(c,uid);recent=(date.fromisoformat(s.today())-timedelta(days=7)).isoformat()
                keys=[r['title'].casefold() for r in c.execute("SELECT title FROM v06_items WHERE uid=? AND kind='keyword'",(uid,)).fetchall()]
                for r in c.execute('SELECT e.* FROM external_campaigns e WHERE e.'+ACTIVE_SOURCE+' AND e.hidden=0 AND e.deadline>=? ORDER BY e.deadline',(s.today(),)).fetchall():
                    fav=s.one(c,'SELECT uid FROM external_favorites WHERE uid=? AND url=?',(uid,r['url']))
                    fit,checks=v.score(me,{'region':r['region'],'channel':r['channel'],'reward':r['fee']})
                    if (fav and r['deadline']<=until) or any(k in (' '.join(str(r[x] or '') for x in ('title','benefit','region'))).casefold() for k in keys) or (fit is not None and fit>=80 and r['first_seen'] and str(r['first_seen'])[:10]>=recent):items.append(r)
                campaigns=c.execute("SELECT c.id,c.title,m.closes FROM campaigns c JOIN v05_campaigns m ON m.cid=c.id WHERE m.status='open' AND m.opens<=? AND m.closes>=? ORDER BY m.closes",(s.today(),s.today())).fetchall();campaigns=[r for r in campaigns if any(k in r['title'].casefold() for k in keys)]
            else:campaigns=c.execute("SELECT c.id,c.title,m.closes FROM campaigns c JOIN v05_campaigns m ON m.cid=c.id WHERE c.owner=? AND m.status='open' AND m.closes>=? AND m.closes<=? ORDER BY m.closes",(uid,s.today(),until)).fetchall()
        return render('''<h1>맞춤 알림</h1><p>페이지 접속 시 최신 조건을 확인합니다. 이메일·푸시 발송은 포함하지 않습니다.</p><section><h2>관심 키워드 및 모집 마감</h2>{% for r in items %}<p><a href="{{r.url}}" rel="noopener noreferrer">{{r.title}}</a> · {{r.deadline}}</p>{% endfor %}{% for r in campaigns %}<p><a href="/campaign/{{r.id}}">{{r.title}}</a> · {{r.closes}}</p>{% endfor %}{% if not items and not campaigns %}<p>새 알림이 없습니다.</p>{% endif %}</section><section><h2>제출 일정 임박 및 초과</h2>{% for r in jobs %}<p><a href="/collaboration/jobs/{{r.id}}">{{r.title}}</a> · {{r.due}}</p>{% else %}<p>해당 일정이 없습니다.</p>{% endfor %}</section>''',items=items,campaigns=campaigns,jobs=jobs)
    @app.get('/collaboration/history')
    def v06_history():
        u=require();uid=u['id']
        if u['role']=='reviewer' and not p.premium(u['plan']):abort(403)
        with db() as c:
            v.sync_applications(c,uid);rows=c.execute("SELECT j.*,u.name,u.id AS other FROM v06_jobs j JOIN users u ON u.id=CASE WHEN j.advertiser=? THEN j.reviewer ELSE j.advertiser END WHERE (j.advertiser=? OR j.reviewer=?) AND j.status='completed' ORDER BY j.id DESC",(uid,uid,uid)).fetchall()
        return render('''<h1>협업 이력 및 재협업</h1>{% for r in rows %}<section><a href="/collaboration/jobs/{{r.id}}">{{r.title}}</a><p>{{r.name}} · 완료</p>{% if u.plan!='FREE' %}<a href="/collaboration/offer/{{r.other}}">다시 협업 제안</a>{% endif %}</section>{% else %}<section>완료된 협업이 없습니다.</section>{% endfor %}''',rows=rows,u=u)
    @app.get('/collaboration/applicants/<int:cid>')
    def v06_applicant_rank(cid):
        u=paid('advertiser')
        with db() as c:
            r=s.one(c,'SELECT * FROM campaigns WHERE id=? AND owner=?',(cid,u['id']))
            if not r:abort(404)
            rows=[]
            for a in c.execute("SELECT * FROM v05_applications WHERE cid=? AND status='applied'",(cid,)).fetchall():
                d=v.data(c,a['reviewer']);d['score'],d['checks']=v.score(d,r);d['stats']=v.stats(c,d['id']);rows.append(d)
            rows.sort(key=lambda d:-(d['score'] if d['score'] is not None else -1))
        return render('''<h1>신청자 자동 분류</h1><a href="/campaign/{{cid}}/applicants">신청자 선정 관리</a>{% for r in rows %}<section><h3>{{r.name}} · {{'미확인' if r.score is none else ('높은 적합도' if r.score>=80 else ('보통 적합도' if r.score>=50 else '낮은 적합도'))}}</h3><p>조건 일치 {{r.score if r.score is not none else '미확인'}}{% if r.score is not none %}%{% endif %}</p>{% if u.plan=='PREMIUM' and r.score is not none and r.score>=80 %}<b>추천 신청자</b>{% endif %}</section>{% else %}<section>신청자가 없습니다.</section>{% endfor %}''',rows=rows,cid=cid,u=u)
    # Preserve legacy endpoints but use the V0.6 transaction when an application is linked.
    old_review=app.view_functions['v05_review'];old_applicants=app.view_functions['v05_applicants']
    def review_bridge(cid):
        u=require('reviewer');uid=u['id']
        if request.method=='GET':return old_review(cid)
        with db() as c:
            v.sync_applications(c,uid);j=s.one(c,'SELECT id,status FROM v06_jobs WHERE cid=? AND reviewer=?',(cid,uid))
        if not j:abort(403)
        # Existing tests and dashboard links still use the legacy submission URL.
        return perform(lambda c:v.change_job(c,uid,j['id'],'submit',title=text('title',True,200),url=url(request.form.get('url')),note=text('note')),'/dashboard')
    app.view_functions['v05_review']=review_bridge
    def applicants_bridge(cid):
        u=require('advertiser');uid=u['id']
        if request.method=='GET':return old_applicants(cid)
        who=number('reviewer');action=text('status',True)
        with db() as c:
            if not s.one(c,'SELECT id FROM campaigns WHERE id=? AND owner=?',(cid,uid)):abort(404)
            v.sync_applications(c,uid);j=s.one(c,'SELECT id,status FROM v06_jobs WHERE cid=? AND reviewer=?',(cid,who))
        target='/campaign/'+str(cid)+'/applicants'
        if action=='completed':
            if not j:abort(400)
            return perform(lambda c:v.change_job(c,uid,j['id'],'complete'),target)
        if action in ('selected','rejected'):
            def decide(c):
                current=s.one(c,'SELECT id,status FROM v06_jobs WHERE cid=? AND reviewer=?',(cid,who))
                if current:
                    c.execute('UPDATE v06_jobs SET id=id WHERE id=?',(current['id'],))
                    current=s.one(c,'SELECT id,status FROM v06_jobs WHERE id=?',(current['id'],))
                    if current['status'] not in ('working','cancelled'):raise ValueError('이미 진행 중인 콘텐츠 검토 또는 완료 기록이 있습니다')
                    if action=='rejected' and s.one(c,'SELECT id FROM v06_submissions WHERE jid=?',(current['id'],)):raise ValueError('제출 이력이 있는 협업은 미선정 처리할 수 없습니다')
                s.decide(c,uid,cid,who,action)
                if current and action=='rejected':c.execute("UPDATE v06_jobs SET status='cancelled' WHERE id=?",(current['id'],));v.event(c,current['id'],uid,'선정 취소')
                v.sync_applications(c,uid)
            return perform(decide,target)
        abort(400)
    app.view_functions['v05_applicants']=applicants_bridge
