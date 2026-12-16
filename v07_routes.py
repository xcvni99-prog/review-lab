import os,csv,io,json
import payment_bridge as bridge
import payment_checkout as checkout
from payment_catalog import SUB,link
from flask import request,redirect,abort,Response,session
import v07_store as v
import v05_store as s
import v05_policy as p
F='<input type="hidden" name="csrf" value="{{token}}">'
def install(app,db,page,require,user,admin_allowed):
    with db() as c:v.migrate(c);bridge.migrate(c)
    def payments_enabled():
        return checkout.enabled()
    def admin():
        u=require()
        if not admin_allowed(u):abort(403)
        return u
    def run(fn,url):
        try:
            with db() as c:fn(c)
        except ValueError as e:return page('<section>{{error}}</section>',error=str(e)),400
        return redirect(url)
    @app.before_request
    def v07_expiry():
        # Expire every managed account so public matching also sees current privileges.
        if request.endpoint=='v07_groble_webhook':return
        with db() as c:v.expire(c)
    @app.post('/api/webhooks/groble')
    def v07_groble_webhook():
        secret=os.getenv('GROBLE_WEBHOOK_SECRET','')
        if not secret:return {'error':'not configured'},503
        if request.content_length is None or not 0<request.content_length<=1000000:return {'error':'invalid length'},400
        raw=request.get_data()
        if not bridge.verify(request.headers,raw,secret):return {'error':'invalid signature'},401
        delivery=request.headers.get('X-Groble-Idempotency-Key')
        if not delivery:return {'error':'missing delivery'},400
        try:
            e=json.loads(raw)
            if e.get('type')=='review_lab.integration_probe':
                with db() as c:c.execute('SELECT id FROM rl_payment_lock WHERE id=1').fetchone()
                return {'status':'probe_ok','payments_enabled':payments_enabled()}
            with db() as c:result=bridge.process(c,e,delivery)
            return {'status':result}
        except (ValueError,TypeError,KeyError):return {'error':'invalid event'},400
        except Exception:return {'error':'processing failed'},503
    def checkout_error(message,destination):
        return page('<h1>결제 신청 확인</h1><section>{{error}}<p><a class="btn" href="{{destination}}">신청 내역 확인</a> <a href="/support?topic=payment">결제 문의</a></p></section>',error=message,destination=destination),400
    @app.post('/billing/ad-checkout')
    def v07_ad_checkout():
        u=require()
        if not payments_enabled():return page('<h1>광고 결제</h1><section>온라인 결제 준비 중입니다. <a href="/ads">광고센터 돌아가기</a></section>'),503
        try:
            with db() as c:url=bridge.ad_link(c,u['id'],request.form.get('id',type=int))
            return redirect(url,code=303)
        except ValueError as e:return checkout_error(str(e),'/ads')
    @app.post('/billing/checkout')
    def v101_subscription_checkout():
        u=require()
        if not payments_enabled():return page('<h1>구독 결제</h1><section>온라인 결제 준비 중입니다. <a href="/plans">요금제 돌아가기</a></section>'),503
        try:
            with db() as c:url=checkout.subscription_link(c,u['id'],request.form.get('role',''),request.form.get('plan',''))
            return redirect(url,code=303)
        except ValueError as e:return checkout_error(str(e),'/billing')
    @app.get('/billing')
    def v07_billing():
        u=user()
        if not u:return page('<h1>구독 및 결제 관리</h1><section>로그인 후 본인의 결제 내역을 확인할 수 있습니다. <a class="btn" href="/login?next=/billing">로그인</a> <a href="/register?next=/billing">회원가입</a></section><p><a href="/plans">요금제 보기</a> · <a href="/ads">광고센터</a> · <a href="/refund-policy">결제·환불 안내</a></p>')
        if u['role'] not in p.PRICES or u['plan'] not in p.PLANS:return page('<h1>구독 및 결제 관리</h1><section>회원 유형 또는 이용 등급 확인이 필요합니다. <a href="/support?topic=payment">1:1 문의</a></section>'),409
        enabled=payments_enabled()
        with db() as c:
            rows=c.execute('SELECT o.*,r.status AS recurring_status,r.expires AS recurring_expires FROM v07_orders o LEFT JOIN rl_recurring r ON r.ref=o.id WHERE o.uid=? ORDER BY o.created DESC,o.id DESC',(u['id'],)).fetchall()
            state=checkout.subscription_state(c,u['id'])
            payments=c.execute('SELECT p.*,o.plan,o.created FROM rl_payments p JOIN v07_orders o ON o.id=p.ref WHERE o.uid=? ORDER BY o.created DESC,p.merchant',(u['id'],)).fetchall()
            adpayments=c.execute('SELECT p.*,a.category,a.days,a.starts,a.ends FROM rl_payments p JOIN rl_ad_refs r ON r.ref=p.ref JOIN v05_ads a ON a.id=r.aid WHERE a.uid=? ORDER BY a.starts DESC,p.merchant',(u['id'],)).fetchall()
        # Only render an existing link when it passes the same order state and amount checks.
        from payment_catalog import PRODUCTS
        links={}
        if enabled and not state['blocked'] and len(state['pending'])==1:
            r=state['pending'][0];code=SUB.get((u['role'],r['plan']))
            if code and r['amount']==PRODUCTS[code][3]:links[r['id']]=link(code,r['id'])
        return page('''<h1>구독 및 결제 관리</h1><section><p>현재 이용 등급 <b>{{u.plan}}</b> · {{'리뷰어' if u.role=='reviewer' else '광고주'}}</p>
        {% if state.sub %}<p>이용 종료 기준일 {{state.sub.expires}} (결제 실패 유예기간은 별도)</p>{% endif %}
        {% if state.recurring %}<p>정기결제 상태: {{recurring_labels.get(state.recurring.status,state.recurring.status)}} · 다음 결제 또는 이용 종료 기준일 {{state.recurring.expires}}</p>{% endif %}
        <p>결제 완료는 서명 검증된 결제 이벤트가 확인된 뒤 반영됩니다. 해지와 환불은 별개의 절차입니다.</p><p><a class="btn" href="{{buyer_orders}}" target="_blank" rel="noopener noreferrer">그로블 주문조회 · 정기결제 해지/결제수단 변경</a></p><p><a href="/refund-policy">결제·환불 안내</a> · <a href="/support?topic=payment">1:1 결제·환불 문의</a> · <a href="/ads">광고센터</a> · <a href="/plans">요금제 비교</a></p>
        {% if not enabled %}<p>온라인 결제 준비 중입니다.</p>{% endif %}
        {% if state.blocked %}<p>이미 이용 중인 구독이 있습니다. 새 구독은 해지 및 이용기간 종료 후 신청할 수 있습니다.</p>{% else %}{% for plan in ['PRO','PREMIUM'] %}{% if not state.pending or (state.pending|length==1 and state.pending[0].plan==plan) %}<form method="post" action="/billing/checkout" class="v06-inline">'''+F+'''<input type="hidden" name="role" value="{{u.role}}"><button name="plan" value="{{plan}}" {% if not enabled %}disabled{% endif %}>{{plan}} · 월 {{'{:,}'.format(prices[loop.index])}}원 {{'결제 이어서 진행' if state.pending else '결제하기'}}</button></form>{% endif %}{% endfor %}{% endif %}</section>
        <section><h2>구독 신청 내역</h2>{% for r in rows %}<section><b>{{r.plan}} · {{'{:,}'.format(r.amount)}}원 · {{order_labels.get(r.status,r.status)}}</b><p>{{recurring_labels.get(r.recurring_status,r.recurring_status or '')}} · 신청일 {{r.created}}</p><p>주문 {{r.id}}</p>
        {% if r.status=='pending' %}{% if links.get(r.id) %}<form method="post" action="/billing/checkout">'''+F+'''<input type="hidden" name="role" value="{{u.role}}"><button name="plan" value="{{r.plan}}">결제창 열기</button></form><a class="btn light" href="{{links[r.id]}}" target="_blank" rel="noopener noreferrer">새 창에서 결제창 열기</a>{% else %}<p>현재 결제 가능한 상태인지 확인이 필요합니다.</p>{% endif %}<form method="post" action="/billing/cancel">'''+F+'''<input type="hidden" name="id" value="{{r.id}}"><button>미결제 신청 취소</button></form><small>결제했다면 신청을 취소하지 말고 문의를 이용하세요. 취소한 주문의 기존 결제창은 닫아 주세요.</small>{% endif %}<p><a href="/support?topic=payment">결제·환불 문의</a></p></section>{% else %}<p>구독 신청 내역이 없습니다.</p>{% endfor %}</section>
        <section><h2>확인된 구독 결제·환불</h2>{% for r in payments %}<p>{{r.plan}} · 결제 {{'{:,}'.format(r.amount)}}원 · 환불 {{'{:,}'.format(r.refunded)}}원 · 결제번호 {{r.merchant}}</p>{% else %}<p>확인된 구독 결제 내역이 없습니다.</p>{% endfor %}</section>
        <section><h2>확인된 광고 결제·환불</h2>{% for r in adpayments %}<p>{{r.category}} {{r.days}}일 · {{r.starts}} ~ {{r.ends}} · 결제 {{'{:,}'.format(r.amount)}}원 · 환불 {{'{:,}'.format(r.refunded)}}원 · 결제번호 {{r.merchant}}</p>{% else %}<p>확인된 광고 결제 내역이 없습니다.</p>{% endfor %}<p><a href="/ads">광고 신청 및 집행 내역</a></p></section>''',u=u,rows=rows,state=state,prices=p.PRICES[u['role']],links=links,enabled=enabled,payments=payments,adpayments=adpayments,buyer_orders=checkout.BUYER_ORDERS,order_labels={'pending':'미결제','paid':'결제 확인','cancelled':'신청 취소'},recurring_labels={'active':'구독 이용 중','past_due':'결제 재시도/유예','cancel_requested':'해지 요청됨','terminated':'해지 완료'})
    @app.post('/billing/order')
    def v07_order():
        u=require();return run(lambda c:v.order(c,u['id'],request.form.get('plan','')),'/billing')
    @app.post('/billing/cancel')
    def v07_cancel():
        u=require();return run(lambda c:v.cancel(c,u['id'],request.form.get('id','')),'/billing')
    @app.route('/admin/billing',methods=['GET','POST'])
    def v07_admin_billing():
        admin()
        if request.method=='POST':
            if request.form.get('verified')!='1':abort(400)
            try:amount=int(request.form.get('amount',''))
            except ValueError:abort(400)
            if payments_enabled():return page('<section>자동 결제 모드에서는 원본 결제 내역을 확인한 후 예외 처리 기록 및 회원 권한 관리 메뉴를 이용하세요.</section>'),409
            return run(lambda c:v.confirm(c,request.form.get('id',''),request.form.get('receipt',''),amount),'/admin/billing')
        with db() as c:
            rows=c.execute('SELECT o.*,u.email FROM v07_orders o JOIN users u ON u.id=o.uid ORDER BY o.created DESC').fetchall();ads=c.execute("SELECT COALESCE(SUM(price),0) AS total FROM v05_ads WHERE paid_at<>''").fetchone()['total']
        return page('''<h1>결제 확인 및 매출</h1><p><a class="btn light" href="/admin/payment-events">웹훅 및 실제 결제 원장</a> · <a href="/admin/support">회원 결제·환불 문의</a></p>{% if automatic %}<p>자동 결제 모드: 실제 결제 원장을 확인한 후 예외 처리 기록과 회원 권한 관리 메뉴를 이용하세요.</p>{% endif %}<section>구독 확인 금액 {{total}}원 · 광고 확인 금액 {{ads}}원 (환불 차감 전)</section>{% for r in rows %}<section>{{r.email}} · {{r.plan}} · {{r.amount}}원 · {{r.status}}<p>주문 {{r.id}}</p>{% if r.status=='pending' and not automatic %}<form method="post" class="v06-form">'''+F+'''<input type="hidden" name="id" value="{{r.id}}"><label>판매자 화면의 고유 결제번호<input name="receipt" required></label><label>실제 결제 금액<input name="amount" type="number" required></label><label><input type="checkbox" name="verified" value="1" required>판매자 화면에서 구매자·상품·금액을 확인했습니다.</label><button>권한 부여</button></form>{% endif %}</section>{% endfor %}''',rows=rows,ads=ads,automatic=payments_enabled(),total=sum(r['amount'] for r in rows if r['status']=='paid'))
    @app.route('/admin/payment-events',methods=['GET','POST'])
    def v07_payment_events():
        actor=admin()
        if request.method=='POST':
            eid=request.form.get('id','');note=request.form.get('note','').strip()
            if not 1<=len(note)<=2000:abort(400)
            with db() as c:
                if not s.one(c,'SELECT id FROM rl_payment_review WHERE id=?',(eid,)):abort(404)
                c.execute('INSERT INTO rl_payment_review_notes VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET actor=excluded.actor,note=excluded.note,resolved=excluded.resolved',(eid,actor['id'],note,s.stamp()))
            return redirect('/admin/payment-events')
        with db() as c:
            totals=c.execute('SELECT product,COUNT(*) AS n,SUM(amount) AS gross,SUM(refunded) AS refunds FROM rl_payments GROUP BY product ORDER BY product').fetchall()
            rows=c.execute('SELECT e.*,r.reason,n.note,n.resolved,p.amount,p.refund_amount,p.currency FROM rl_payment_events e LEFT JOIN rl_payment_review r ON r.id=e.id LEFT JOIN rl_payment_review_notes n ON n.id=e.id LEFT JOIN rl_payment_snapshots p ON p.id=e.id ORDER BY e.occurred DESC LIMIT 200').fetchall()
        from payment_catalog import PRODUCTS
        return page('''<h1>웹훅 및 실제 결제 원장</h1><p>검증된 결제 내역 기준 · 관리자 수동 승인 내역 별도</p><section><h2>상품별 결제와 환불</h2>{% for x in totals %}<p>{{x.product}} · {{products.get(x.product)}} · {{x.n}}회 · 결제 {{x.gross}}원 · 환불 {{x.refunds}}원 · 차감 후 {{x.gross-x.refunds}}원</p>{% else %}<p>검증된 결제 내역 없음</p>{% endfor %}</section><section><h2>최근 이벤트 (최대 200건)</h2>{% for x in rows %}<section><b>{{x.kind}} · {{x.outcome}}</b><p>상품 {{x.product}} · 결제번호 {{x.merchant}} · 주문 {{x.ref}}</p><p>결제 {{x.amount if x.amount is not none else '미표시'}} · 환불 {{x.refund_amount if x.refund_amount is not none else '미표시'}} {{x.currency or ''}}</p>{% if x.reason %}<p>{{x.reason}}</p><p>{{x.note or '관리자 확인 필요'}} {{x.resolved or ''}}</p><form method="post">'''+F+'''<input type="hidden" name="id" value="{{x.id}}"><label>처리 기록 (권한 자동 변경 없음)<textarea name="note" maxlength="2000" required></textarea></label><button>확인 기록 저장</button></form>{% endif %}</section>{% else %}<p>수신 기록 없음</p>{% endfor %}</section>''',totals=totals,rows=rows,products=PRODUCTS)
    @app.get('/operating-policy')
    def v07_operating_policy():
        return page('''<h1>서비스 운영 안내</h1><section><h2>구독 및 결제</h2><p>유료 구독은 회원 유형과 선택한 요금제에 따라 1개월 단위로 갱신됩니다. 결제 결과가 확인된 뒤 이용 권한이 반영됩니다. 결제창에서 돌아오는 것만으로 결제 완료가 확정되지는 않습니다. 구독 신청 및 상태는 구독 및 결제 메뉴에서 확인할 수 있습니다.</p><p>정기결제 해지는 <a href="https://www.groble.im/manage/purchase" target="_blank" rel="noopener noreferrer">그로블 주문조회</a>에서 요청할 수 있습니다. 결제 실패 및 재시도에 따른 이용 기간은 확인된 결제 이벤트에 따라 반영됩니다. 해지와 이미 결제한 금액의 환불은 별개입니다.</p><a href="https://www.groble.im/help/guides/payment-settlement-refund" target="_blank" rel="noopener noreferrer">그로블 결제·환불 안내</a></section><section><h2>홍보 광고</h2><p>광고센터에서 노출 카테고리와 집행 기간을 선택합니다. 리뷰어는 카테고리별 최대 3명, 광고주는 최대 1개 업체가 노출됩니다. 결제 확인 및 집행 조건 충족 후 신청한 기간에 노출됩니다. 특정 조회수나 협업 성사, 매출을 보장하는 상품은 아닙니다.</p></section><section><h2>협업 및 보상</h2><p>리뷰어와 광고주는 합의된 원고료 및 보상을 직접 지급하고 수령합니다. 체험단 설계소는 거래 대금을 보관하거나 정산하지 않으며 중개 수수료는 0%입니다. 적합도는 등록 조건 일치 점수로 선정 확률이 아닙니다.</p></section><section><h2>회원 정보 및 신고</h2><p>공개 프로필의 활동 정보는 다른 회원에게 표시될 수 있습니다. 공개 여부는 프로필 관리에서 변경할 수 있습니다. 유료 회원의 방문 통계는 공개 프로필과 플랫폼 내 방문 기록을 기준으로 제공됩니다. 타인 정보 도용, 허위 작업물, 허위 평가 및 부정한 광고 신청은 금지됩니다.</p><p>서비스 이용 문제는 신고 관리에서 접수할 수 있습니다. 결제 관련 문의는 <a href="/support">1:1 문의</a>에서 주문 식별값을 기재하고 카드번호나 비밀번호는 입력하지 마세요.</p><a href="/guide">사용 가이드</a> · <a href="/reports">신고 관리</a> · <a href="/billing">구독 관리</a></section>''')
    @app.get('/performance')
    def v07_performance():
        u=require();uid=u['id']
        with db() as c:
            rows=v.stats(c,uid);metrics=v.performance(c,uid,rows);visits=c.execute('SELECT day,COUNT(*) AS n FROM v07_views WHERE target=? GROUP BY day ORDER BY day DESC',(uid,)).fetchall() if p.paid(u['plan']) else []
            visitors=c.execute('SELECT x.day,u.name FROM v07_views x JOIN users u ON u.id=x.viewer WHERE x.target=? AND u.public=1 ORDER BY x.day DESC',(uid,)).fetchall() if u['role']=='reviewer' and p.premium(u['plan']) else []
        months={}
        for r in rows:
            if r['confirmed']:
                m=r['confirmed'][:7];months[m]=months.get(m,0)+(r['received'] or 0)
        return page('''<h1>활동 및 수익 통계</h1><section>전체 {{rows|length}}건 · 완료 {{done}}건 · 완료 약정 원고료 {{total}}원{% if u.role=='reviewer' %} · 수령 확인 {{received}}원{% endif %}<p>플랫폼 내부 활동 기준이며 원고료는 직접 지급합니다.</p><p>전체 등록 캠페인 대비 완료 비율 {{metrics.completion if metrics.completion is not none else "미집계"}}{% if metrics.completion is not none %}%{% endif %}</p>{% if u.plan=='PREMIUM' or (u.role=='advertiser' and u.plan=='PRO') %}<a href="/performance/csv">보고서 다운로드</a>{% endif %}</section>{% if u.plan!='FREE' and u.role=='reviewer' %}<section><h2>월별 수령 확인 보고서</h2>{% for m,n in months %}<p>{{m}} · {{n}}원</p>{% else %}<p>수령 확인 기록 없음</p>{% endfor %}</section>{% endif %}{% if u.plan!='FREE' %}<section><h2>월별 활동 분석</h2>{% for month,m in metrics.monthly %}<p>{{month}} · 시작 {{m.count}}건 · 현재 완료 {{m.completed}}건 · 완료 약정 원고료 {{m.reward}}원</p>{% else %}<p>활동 기록 없음</p>{% endfor %}</section><section><h2>{{'내 모집 공고 경쟁률' if u.role=='advertiser' else '관심 외부 공고 경쟁률'}}</h2>{% for x in metrics.competition %}<p>{{x.title}} · 신청 {{x.applicants}} / 모집 {{x.capacity}} · {{'%.2f'|format(x.applicants/x.capacity) if x.capacity>0 else '미확인'}}{% if x.capacity>0 %}:1{% endif %}</p>{% else %}<p>확인 가능한 인원 데이터 없음</p>{% endfor %}</section>{% if u.plan=='PREMIUM' %}<section><h2>고급 성과 분석</h2><p>완료 협업 상대 {{metrics.partners}}명 · 반복 협업 상대 {{metrics.repeat_partners}}명 · 누적 고유 방문 회원 {{metrics.unique_visitors}}명</p><p>완료 캠페인 평균 약정 원고료 {{metrics.average_reward if metrics.average_reward is not none else '미집계'}}</p></section>{% endif %}<section><h2>일별 프로필 조회 (회원별 하루 1회)</h2>{% for x in visits %}<p>{{x.day}} · {{x.n}}회</p>{% endfor %}{% for x in visitors %}<p>{{x.day}} · {{x.name}}</p>{% endfor %}</section>{% endif %}<section><h2>캠페인 이력</h2>{% for r in rows %}<p>{{r.title}} · {{r.status}} · {{r.reward}}원{% if u.role=='reviewer' and r.status=='completed' and not r.confirmed %}<form method="post" action="/performance/reward">'''+F+'''<button name="id" value="{{r.id}}">원고료 수령 확인</button></form>{% endif %}</p>{% endfor %}</section>''',u=u,rows=rows,metrics=metrics,visits=visits,visitors=visitors,months=sorted(months.items(),reverse=True),done=sum(r['status']=='completed' for r in rows),total=sum(r['reward'] for r in rows if r['status']=='completed'),received=sum(r['received'] or 0 for r in rows))
    @app.post('/performance/reward')
    def v07_reward():
        u=require('reviewer');return run(lambda c:v.reward(c,u['id'],request.form.get('id',type=int)),'/performance')
    @app.get('/performance/csv')
    def v07_csv():
        u=require()
        if not (p.premium(u['plan']) or (u['role']=='advertiser' and p.paid(u['plan']))):abort(403)
        with db() as c:rows=v.stats(c,u['id'])
        out=io.StringIO();w=csv.writer(out);w.writerow(['제목','상태','약정 원고료','수령 확인 금액'])
        for r in rows:
            title=r['title'];w.writerow(["'"+title if title.lstrip().startswith(('=','+','-','@')) else title,r['status'],r['reward'],r['received']])
        return Response('\ufeff'+out.getvalue(),content_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename=performance.csv'})
    @app.route('/reports',methods=['GET','POST'])
    def v07_reports():
        u=require()
        if request.method=='POST':return run(lambda c:v.report(c,u['id'],request.form.get('target',type=int),request.form.get('reason','')),'/reports')
        with db() as c:rows=c.execute('SELECT * FROM v07_reports WHERE uid=? ORDER BY created DESC',(u['id'],)).fetchall()
        return page('''<h1>신고 관리</h1><section><form method="post" class="v06-form">'''+F+'''<label>신고 대상 회원 번호<input type="number" name="target" value="{{target or ''}}" required></label><label>신고 사유<textarea name="reason" required maxlength="2000"></textarea></label><button>신고 접수</button></form></section>{% for r in rows %}<section>{{r.created}} · {{r.status}}<p>{{r.reason}}</p><p>{{r.resolution}}</p></section>{% endfor %}''',rows=rows,target=request.args.get('target',type=int))
    @app.route('/admin/reports',methods=['GET','POST'])
    def v07_admin_reports():
        admin()
        if request.method=='POST':
            note=request.form.get('note','').strip()
            if not note or len(note)>2000:abort(400)
            with db() as c:c.execute("UPDATE v07_reports SET status='closed',resolution=? WHERE id=? AND status='open'",(note,request.form.get('id','')))
            return redirect('/admin/reports')
        with db() as c:rows=c.execute('SELECT * FROM v07_reports ORDER BY created DESC').fetchall()
        return page('''<h1>관리자 신고 관리</h1>{% for r in rows %}<section>{{r.uid}} → {{r.target}} · {{r.status}}<p>{{r.reason}}</p><p>{{r.resolution}}</p>{% if r.status=='open' %}<form method="post" class="v06-form">'''+F+'''<input type="hidden" name="id" value="{{r.id}}"><textarea name="note" required></textarea><button>처리 완료</button></form>{% endif %}</section>{% endfor %}''',rows=rows)
    @app.get('/admin/operations')
    def v07_operations():
        admin()
        with db() as c:
            users=c.execute('SELECT role,plan,COUNT(*) AS n FROM users GROUP BY role,plan').fetchall();jobs=c.execute('SELECT status,COUNT(*) AS n FROM v06_jobs GROUP BY status').fetchall()
        return page('''<h1>서비스 운영 통계</h1><section><h2>회원 현황</h2>{% for r in users %}<p>{{r.role}} · {{r.plan}} · {{r.n}}명</p>{% endfor %}<h2>캠페인 현황</h2>{% for r in jobs %}<p>{{r.status}} · {{r.n}}건</p>{% endfor %}<a href="/admin/billing">매출 관리</a> · <a href="/admin/reports">신고 관리</a></section>''',users=users,jobs=jobs)
    @app.after_request
    def v07_profile_view(response):
        if request.method=='GET' and response.status_code==200 and request.endpoint in ('v05_reviewer','v05_advertiser') and session.get('uid'):
            with db() as c:v.view(c,session['uid'],request.view_args['uid'])
        return response
