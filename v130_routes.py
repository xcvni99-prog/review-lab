"""Editorial pages and notification UI. All mutations use existing CSRF middleware."""
from flask import request,redirect,abort
import v130_store as s
F='<input type="hidden" name="csrf" value="{{token}}">'
AD_CARD='''<div class="v130-ad-grid">{% for a in ads %}<article class="v130-ad-card">{% if a.image %}<img src="{{a.image}}" alt="" loading="lazy" referrerpolicy="no-referrer">{% else %}<div class="v130-ad-art" aria-hidden="true">✦</div>{% endif %}<div class="v130-ad-copy"><small>AD · 유료 홍보</small><h3>{{a.business or a.name}}</h3><p>{{a.category}}</p>{% if a.bio %}<p>{{a.bio}}</p>{% endif %}<a class="btn" href="/ads/{{a.id}}/visit">프로필 보기</a></div></article>{% endfor %}</div>'''
CSS='''
.v130-ad-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:16px}.v130-ad-card{background:white;border:1px solid #e4dcef;border-radius:16px;overflow:hidden;min-width:0}.v130-ad-card img,.v130-ad-art{width:100%;height:150px;object-fit:cover;display:block}.v130-ad-art{display:grid;place-items:center;background:linear-gradient(125deg,#e6ddfb,#fadde5,#dcecfb);font-size:52px;color:#75638c}.v130-ad-copy{padding:18px}.v130-ad-copy small{color:#645080;font-weight:700}.v130-ad-copy h3{margin:6px 0}.v130-ad-copy p{overflow-wrap:anywhere}.v130-content{white-space:pre-wrap;overflow-wrap:anywhere}.v130-banner{border:1px solid #e5e3eb;border-radius:16px;padding:20px;margin:0 0 16px}.v130-banner.lavender{background:#e6ddfb}.v130-banner.pink{background:#fadde5}.v130-banner.blue{background:#dcecfb}.v130-banner.mint{background:#def2e7}.v130-notice{border-left:4px solid #a18ac9}.v130-alert-link{display:inline-block;font-weight:700}.v130-alert-link span{background:#6b558b;color:white;border-radius:12px;padding:2px 7px}.v130-welcome-dialog{border:1px solid #e4dcef;border-radius:20px;padding:24px;width:min(420px,92vw);color:#222}.v130-welcome-dialog::backdrop{background:#2226}.v130-welcome-dialog .v130-banner{background:linear-gradient(125deg,#e6ddfb,#dcecfb)}.v130-welcome-dialog button{margin-top:12px}.v130-editor{display:grid!important;gap:8px}.v130-editor textarea,.v130-editor input:not([type=hidden]){max-width:100%;width:100%}.v130-editor label{display:block}.v130-notification{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}.v130-notification form{margin:0}.v130-notification.unread{border-left:4px solid #a18ac9}
'''

def install(app,db,page,require,admin_allowed):
    with db() as c:s.migrate(c)
    @app.get('/notices')
    def v130_notices():
        with db() as c:rows=s.content(c,'notice')
        return page('''<h1>공지사항</h1>{% for r in rows %}<section class="v130-notice"><small>{{'상단 고정 · ' if r.pinned else ''}}{{r.updated[:10]}}</small><h2>{{r.title}}</h2><p class="v130-content">{{r.body}}</p>{% if r.link %}<a class="btn light" href="{{r.link}}" rel="noopener noreferrer">자세히 보기</a>{% endif %}</section>{% else %}<section class="v142-empty"><span aria-hidden="true">✦</span><p>등록된 공지사항이 없습니다.</p></section>{% endfor %}''',rows=rows)
    @app.route('/notifications',methods=['GET','POST'])
    def v130_notifications():
        u=require()
        with db() as c:
            if request.method=='POST':s.mark(c,u['id'],request.form.get('key',''),external=True);return redirect('/notifications')
            rows=s.notifications(c,u['id'],external=True)
        return page('''<h1>알림센터</h1><form method="post">'''+F+'''<button name="key" value="all">모두 읽음</button></form>{% for r in rows %}<section class="v130-notification {{'' if r.read else 'unread'}}"><div><small>{{r.kind}} · {{'읽음' if r.read else '새 알림'}}</small><h3><a href="{{r.link}}">{{r.title}}</a></h3></div>{% if not r.read %}<form method="post">'''+F+'''<button name="key" value="{{r.key}}">읽음 처리</button></form>{% endif %}</section>{% else %}<section class="v142-empty"><span aria-hidden="true">✦</span><p>새로운 알림이 없습니다.</p></section>{% endfor %}''',rows=rows)
    @app.route('/admin/content',methods=['GET','POST'])
    def v130_admin_content():
        u=require()
        if not admin_allowed(u):abort(403)
        kind=request.args.get('kind','notice')
        if kind not in ('notice','banner'):abort(400)
        with db() as c:
            if request.method=='POST':
                try:
                    ident=request.form.get('id') or None
                    if request.form.get('action')=='delete':s.remove(c,ident,kind)
                    else:s.save(c,kind,request.form.get('title',''),request.form.get('body',''),request.form.get('link',''),request.form.get('tone','lavender'),request.form.get('enabled')=='1',request.form.get('pinned')=='1',ident)
                except ValueError as e:return page('<h1>입력 확인</h1><p>{{error}}</p><a href="/admin/content">돌아가기</a>',error=str(e)),400
                return redirect('/admin/content?kind='+kind)
            rows=s.content(c,kind,True)
        return page('''<h1>공지사항 및 배너 관리</h1><a class="btn light" href="/admin/content?kind=notice">공지사항</a> <a class="btn light" href="/admin/content?kind=banner">메인 배너</a>{% for r in [none]+rows|list %}<section><h2>{{r.title if r else '새 콘텐츠 등록'}}</h2><form class="v130-editor" method="post">'''+F+'''<input type="hidden" name="id" value="{{r.id if r else ''}}"><label>제목<input name="title" maxlength="100" required value="{{r.title if r else ''}}"></label><label>내용<textarea name="body" maxlength="2000" required>{{r.body if r else ''}}</textarea></label><label>이동 링크 (선택)<input name="link" value="{{r.link if r else ''}}"></label><label>색상<select name="tone">{% for t in tones %}<option value="{{t}}" {% if r and r.tone==t %}selected{% endif %}>{{t}}</option>{% endfor %}</select></label><label><input type="checkbox" name="enabled" value="1" {% if not r or r.enabled %}checked{% endif %}>공개</label><label><input type="checkbox" name="pinned" value="1" {% if r and r.pinned %}checked{% endif %}>상단 고정</label><button>저장</button></form>{% if r %}<form method="post">'''+F+'''<input type="hidden" name="id" value="{{r.id}}"><button name="action" value="delete" onclick="return confirm('삭제하시겠습니까?')">삭제</button></form>{% endif %}</section>{% endfor %}''',rows=rows,tones=s.TONES)

    @app.route('/ads/creative',methods=['GET','POST'])
    def v130_creative():
        u=require()
        if u['role'] not in ('reviewer','advertiser'):abort(403)
        with db() as c:
            if request.method=='POST':
                try:s.save_creative(c,u['id'],request.form.get('image',''),request.form.get('description',''))
                except ValueError as e:return page('<h1>홍보 카드 입력 확인</h1><p>{{error}}</p><a href="/ads/creative">돌아가기</a>',error=str(e)),400
                return redirect('/ads/creative')
            row=c.execute('SELECT image,description FROM v130_creative WHERE uid=?',(u['id'],)).fetchone()
            sample=s.enrich_ads(c,[dict(uid=u['id'],id=0,name=u['name'],category=u['category'])])[0]
        return page('''<h1>홍보 카드 꾸미기</h1><p>공개 프로필을 홍보할 때 표시될 대표 이미지와 소개입니다. 저장만으로 광고가 시작되거나 결제되지는 않습니다.</p><section><form method="post" class="v130-editor">'''+F+'''<label>대표 이미지 HTTPS 주소 (선택)<input name="image" maxlength="1000" value="{{row.image if row else ''}}"></label><label>홍보 소개 (180자 이내, 선택)<textarea name="description" maxlength="180">{{row.description if row else ''}}</textarea></label><button>저장</button></form></section><section><h2>카드 미리보기</h2><article class="v130-ad-card">{% if sample.image %}<img src="{{sample.image}}" alt="" referrerpolicy="no-referrer">{% else %}<div class="v130-ad-art">✦</div>{% endif %}<div class="v130-ad-copy"><small>AD · 유료 홍보</small><h3>{{sample.business or sample.name}}</h3><p>{{sample.category}}</p><p>{{sample.bio}}</p></div></article></section><a class="btn light" href="/ads">광고센터로 돌아가기</a>''',row=row,sample=sample)
