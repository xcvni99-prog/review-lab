"""Member-facing convenience pages. Existing campaign and payment actions unchanged."""
from flask import request, redirect, abort
import v131_store as s

CARDS='''<div class="grid">{% for r in rows %}<section><small>{{r.source}} · {{r.kind or '유형 미확인'}}</small><h3>{{r.title}}</h3><p>{{r.region or '지역 미확인'}} · {{r.channel or '채널 미확인'}}</p>{% if r.reasons %}<p>{{r.reasons|join(' · ')}}</p>{% endif %}<p>마감 {{r.deadline}}</p>{% if r.viewed %}<small>최근 열람 {{r.viewed[:16]|replace('T',' ')}}</small>{% endif %}<p><a class="btn light" href="{{r.visit}}" target="_blank" rel="noopener noreferrer">원본 공고</a></p>{% if history_mode %}<form method="post" action="/external/recent"><input type="hidden" name="csrf" value="{{token}}"><button name="url" value="{{r.url}}">기록 삭제</button></form>{% endif %}</section>{% else %}<section class="v142-empty"><span aria-hidden="true">✦</span><p>표시할 공고가 없습니다.</p><a class="btn light" href="/external">체험단 둘러보기</a></section>{% endfor %}</div>'''
PROFILE='''<section><h2>내 프로필 완성도 · {{completion.percent}}%</h2><progress style="width:100%;accent-color:#987dbd" value="{{completion.percent}}" max="100"></progress><p>공개 프로필과 활동 정보 기준입니다. 휴대폰 번호 입력은 점수에 포함하지 않습니다.</p>{% for label,done,href in completion.checks %}<p>{{'완료' if done else '미등록'}} · <a href="{{href}}">{{label}}</a></p>{% endfor %}</section>'''

def install(app,db,page,require,user):
    with db() as c:s.migrate(c)
    @app.get('/external/visit')
    def v131_visit():
        url=request.args.get('url','');u=user()
        with db() as c:
            if not s.lookup(c,url):abort(404)
            if u:s.record(c,u['id'],url)
        return redirect(url,code=302)
    @app.route('/external/recent',methods=['GET','POST'])
    def v131_recent():
        u=require()
        with db() as c:
            if request.method=='POST':
                s.clear(c,u['id'],None if request.form.get('action')=='clear' else request.form.get('url',''));return redirect('/external/recent')
            rows=s.history(c,u['id'])
        return page('<h1>최근 본 공고</h1><p>원본 공고를 연 최근 50개 기록을 계정에 저장합니다.</p><form method="post"><input type="hidden" name="csrf" value="{{token}}"><button name="action" value="clear" onclick="return confirm(\'모든 열람 기록을 삭제할까요?\')">전체 삭제</button></form>'+CARDS,rows=rows,history_mode=True)
    @app.get('/external/recommended')
    def v131_recommended():
        u=require('reviewer')
        with db() as c:rows=s.recommendations(c,u['id'])
        return page('<h1>나에게 맞는 체험단</h1><p>활동 분야·지역·채널, 관심 공고 및 저장 검색 조건에 맞는 모집 중 공고입니다.</p><p><a href="/profile">활동 정보 설정</a> · <a href="/external?tab=saved">관심 공고</a> · <a href="/external">검색 조건 저장</a></p>'+CARDS,rows=rows,history_mode=False)
