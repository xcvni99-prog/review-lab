"""Launch preparation: support, usage guide and transparent policy pages."""
from flask import request, redirect, abort
import v10_support as support
from payment_checkout import BUYER_ORDERS
F='<input type="hidden" name="csrf" value="{{ token }}">'

def install(app,db,page,require,admin_allowed,user):
    with db() as c:support.migrate(c)
    def guide():
        return page('''<h1>사용 가이드</h1><p>체험단 검색부터 협업, 구독 및 광고 관리까지 이용 방법을 확인하세요.</p><div class="grid"><section><h2>리뷰어 시작하기</h2><ol><li><a href="/register?role=reviewer">리뷰어 회원가입</a> 후 <a href="/profile">프로필</a>에서 분야·지역·SNS를 등록합니다.</li><li><a href="/external">외부 체험단</a>에서 지역·채널·유형을 검색하고 원본 공고에서 신청합니다. 관심 공고는 로그인 후 저장합니다. 상세 검색 조건에서 원고료·경쟁률·마감일·모집 및 신청 인원을 조합하고, 검색을 실행한 뒤 조건 이름을 지정해 저장하거나 불러올 수 있습니다. 카드형·목록형 보기도 선택할 수 있습니다.</li><li><a href="/#search">자체 체험단</a> 신청과 선정 여부는 <a href="/dashboard">내 대시보드</a>에서 확인합니다. 진행 중 협업, 대기 제안, 제출 일정과 본인 수령 확인 원고료를 확인할 수 있으며 기존 활동 내역은 상세 화면에서 확인합니다.</li><li><a href="/portfolio">포트폴리오</a>를 등록합니다. PRO 이상은 <a href="/mediakit">미디어킷</a>과 <a href="/reviewer/opportunities">수익 기회 전용관</a>을 이용할 수 있습니다.</li></ol></section><section><h2>광고주 시작하기</h2><ol><li><a href="/register?role=advertiser">광고주 회원가입</a> 후 <a href="/profile">프로필</a>과 <a href="/brands">브랜드</a>를 등록합니다.</li><li><a href="/campaign/new">공고 등록</a>에서 모집 조건과 혜택을 입력합니다.</li><li><a href="/reviewers">리뷰어 검색</a>과 관심 등록 후 <a href="/collaboration">협업 센터</a>에서 제안을 관리합니다.</li><li><a href="/campaign/manage">내 캠페인 관리</a>에서 모집 상태, 신청 인원, 선정 정원 및 완료 현황을 확인하고 신청자 관리로 이동합니다. PRO 이상은 <a href="/campaign/templates">공고 템플릿</a>을 사용할 수 있습니다.</li></ol></section></div><section><h2>협업 진행</h2><p><a href="/collaboration/offers">받은·보낸 제안</a>에서 받은·보낸 제안과 상태를 검색하고, 수락 후 <a href="/collaboration/jobs">캠페인 관리</a>에서 상태별 협업을 검색하고 제출 기한 경과, 원고료순, 제출일순으로 확인합니다. 상세 화면에서 콘텐츠·수정 요청을 관리합니다. <a href="/collaboration/calendar">일정 캘린더</a>에서 제출일을 확인합니다. 유료 회원은 <a href="/collaboration/alerts">맞춤 알림</a>을 페이지에서 확인하며 이메일·푸시 발송은 제공하지 않습니다.</p><p><a href="/performance">활동 및 수익 통계</a>는 플랫폼 내 기록을 기준으로 집계합니다. 원고료는 회원 간 직접 지급·수령하며 거래 중개 수수료는 0%입니다.</p></section><section><h2>구독 및 홍보 광고</h2><ol><li><a href="/plans">요금제</a>에서 회원 유형별 월 구독료와 혜택을 확인합니다.</li><li><a href="/plans">요금제</a>에서 본인의 회원 유형에 맞는 PRO 또는 PREMIUM 결제하기를 선택합니다. 매월 자동 갱신되는 구독입니다. 로그인 후 신청하면 그로블 결제창으로 이동하고, 서명 검증된 결제 결과 확인 후 등급이 반영됩니다. 신청과 결제 내역은 <a href="/billing">구독 및 결제</a>에서 확인합니다.</li><li><a href="/ads">광고센터</a>에서 로그인 전에도 기간별 가격을 비교할 수 있습니다. 로그인하고 공개 프로필을 설정한 후 카테고리·시작일·기간을 선택하고 광고 노출 미리보기에서 실제 노출 위치·할인 금액·잔여 자리를 확인한 후 광고 신청 및 결제를 누르면 그로블 일회성 결제창으로 이동합니다. 정원 및 집행 조건이 충족되어야 광고가 노출됩니다.</li><li>정기결제 해지는 <a href="https://www.groble.im/manage/purchase" target="_blank" rel="noopener noreferrer">그로블 주문조회</a>에서 요청합니다. 결제 누락·환불·계정 문제는 <a href="/support">1:1 문의</a>로 접수합니다.</li></ol><p><a href="/operating-policy">운영 안내</a> · <a href="/terms">이용 기준</a> · <a href="/privacy">개인정보 처리 안내</a> · <a href="/refund-policy">결제·환불 안내</a></p></section>''')
    app.view_functions['guide']=guide
    @app.get('/terms')
    def v10_terms():
        return page('''<h1>서비스 이용 기준</h1><section><h2>서비스 범위</h2><p>외부 체험단 정보 탐색, 자체 공고, 회원 간 협업 관리, 유료 구독 및 홍보 광고를 제공합니다. 외부 공고의 신청·선정·보상은 원본 플랫폼의 조건을 따릅니다.</p><h2>회원의 이용 기준</h2><p>본인의 정보를 등록하고 타인의 개인정보 도용, 허위 작업물·평가, 중복 결제번호 등록, 부정 광고 신청 및 타인의 권리 침해를 하지 않습니다.</p><h2>협업과 광고</h2><p>협업 조건은 당사자가 합의하고 원고료는 직접 지급·수령합니다. 거래 중개 수수료는 0%입니다. 홍보 광고는 정해진 기간에 노출되며 협업 성사나 조회수를 보장하지 않습니다.</p><h2>이용 문의</h2><p>계정, 서비스 오류, 결제 및 환불은 <a href="/support">1:1 문의</a>, 회원 관련 신고는 <a href="/reports">신고 관리</a>를 이용합니다.</p></section><p>이 페이지는 현재 기능의 이용 기준 안내입니다. 정식 약관 전문은 운영자 확정 후 별도로 게시합니다.</p>''')
    @app.get('/privacy')
    def v10_privacy():
        return page('''<h1>개인정보 처리 안내</h1><section><h2>서비스에서 사용하는 정보</h2><p>회원가입 이메일, 이름, 비밀번호 해시, 회원 유형과 등급, 등록한 활동 분야·지역·SNS·사업자 정보, 협업·신청·결제 참조번호, 저장한 검색 조건 및 서비스 이용 기록을 기능 제공과 계정 관리에 사용합니다.</p><h2>공개 범위</h2><p>공개 프로필로 설정하면 등록한 활동 정보가 다른 회원의 검색 및 프로필에 표시될 수 있습니다. <a href="/profile">프로필 관리</a>에서 공개 여부를 변경할 수 있습니다. 포트폴리오의 열람 범위는 회원 권한을 따릅니다.</p><h2>결제 및 문의</h2><p>결제는 외부 그로블 결제창에서 진행합니다. 서비스는 상품·주문 참조값과 결제 이벤트를 기록합니다. 문의에 카드번호, 비밀번호 또는 시크릿 키를 입력하지 마세요.</p><h2>정보 관련 요청</h2><p>정보 열람·정정·삭제 등 계정 관련 요청은 <a href="/support">1:1 문의</a>로 접수할 수 있습니다.</p></section><p>현재 기능에 대한 안내이며, 처리자 정보·보유 기간·위탁 및 국외 이전 등 정식 개인정보 처리방침 필수 사항은 운영자 확정 후 게시합니다.</p>''')
    @app.get('/refund-policy')
    def v10_refund():
        return page('''<h1>결제·환불 안내</h1><section><h2>구독</h2><p>회원 유형별 월 구독료는 <a href="/plans">요금제</a>에서 확인하고 신청할 수 있습니다. 매월 자동 갱신되며, 결제 완료 이벤트가 확인되면 이용 권한이 반영됩니다. 기존 정기결제 해지와 이용 기간 종료 후 다른 요금제를 신청할 수 있습니다.</p><h2>해지와 환불</h2><p>정기결제 해지는 <a href="https://www.groble.im/manage/purchase" target="_blank" rel="noopener noreferrer">그로블 주문조회</a>에서 요청합니다. 해지와 이미 납부한 결제의 환불은 별개입니다. 해지 요청만으로 이미 결제한 이용 기간이 즉시 끝나거나 환불되는 것은 아닙니다. 회차별 환불과 부분 환불은 원장에 기록되고 관리자 확인 대상이 됩니다.</p><h2>광고</h2><p>광고는 선택한 기간·카테고리의 별도 일회성 결제입니다. 전액 환불 이벤트 확인 시 해당 광고 노출이 중단됩니다.</p><h2>청약철회 및 환급</h2><p>관계 법령에 따른 소비자의 청약철회·환급 권리를 보장합니다. 유료 서비스 이용 여부, 제공 내용, 신청 시점과 관련 법령을 확인하여 처리하며, 법정 권리를 이 안내로 제한하지 않습니다. 제공되지 않았거나 계약 내용과 다르게 제공된 서비스의 결제 문제도 아래 접수 경로에서 확인합니다.</p><h2>결제 문제 접수</h2><p>결제·환불 문의는 <a href="/support?topic=payment">1:1 문의</a>에서 주문 식별값과 문의 내용을 남겨 주세요. <a href="/billing">구독 및 결제 관리</a>에서 본인의 결제·환불 내역을 확인할 수 있습니다. 구매자가 그로블에서 취소·환불을 요청하려면 <a href="https://www.groble.im/manage/purchase" target="_blank" rel="noopener noreferrer">그로블 주문조회</a>를 이용하세요. 실제 환불은 그로블 판매자 처리 및 관계 법령에 따른 조건을 확인합니다.</p></section><p>이 안내는 구현된 처리 방식이며 법정 청약철회 및 구체적인 환불 산정 기준을 제한하지 않습니다. 정식 환불 정책은 운영자 확정 후 게시합니다.</p>''')
    @app.route('/support',methods=['GET','POST'])
    def v10_inquiry():
        if request.method=='GET':
            # Guest may read contact instructions without accessing any member data.
            if not user():
                return page('<h1>1:1 문의</h1><section>로그인 후 결제·환불 및 계정 문의를 접수할 수 있습니다. <a class="btn" href="/login?next=/support">로그인</a> <a href="/register?next=/support">회원가입</a><p>구매 내역은 <a href="{{orders}}" target="_blank" rel="noopener noreferrer">그로블 주문조회</a>에서도 확인할 수 있습니다.</p></section>',orders=BUYER_ORDERS)
        u=require()
        if request.method=='POST':
            try:
                with db() as c:support.create(c,u['id'],request.form.get('topic',''),request.form.get('message',''))
            except ValueError as e:return page('<h1>1:1 문의</h1><section>{{error}} <a href="/support">돌아가기</a></section>',error=str(e)),400
            return redirect('/support',303)
        with db() as c:rows=support.own(c,u['id'])
        return page('''<h1>1:1 문의</h1><section><p>본인 문의는 본인과 관리자만 열람할 수 있습니다. 카드번호·비밀번호·시크릿 키는 입력하지 마세요.</p><form method="post" class="v06-form">'''+F+'''<label>문의 유형<select name="topic">{% for t in topics %}<option {% if t==selected %}selected{% endif %}>{{t}}</option>{% endfor %}</select></label><label>문의 내용<textarea name="message" maxlength="2000" required></textarea></label><button>문의 접수</button></form></section><h2>내 문의 내역</h2>{% for r in rows %}<section><b>{{r.topic}} · {{'접수' if r.status=='open' else '답변 완료'}}</b><p>{{r.created}}</p><p class="v10-message">{{r.message}}</p>{% if r.answer %}<h3>관리자 답변</h3><p class="v10-message">{{r.answer}}</p><small>{{r.answered}}</small>{% endif %}</section>{% else %}<section>접수된 문의가 없습니다.</section>{% endfor %}''',rows=rows,topics=support.TOPICS,selected='결제·환불' if request.args.get('topic')=='payment' else '')
    @app.route('/admin/support',methods=['GET','POST'])
    def v10_admin_inquiry():
        u=require()
        if not admin_allowed(u):abort(403)
        if request.method=='POST':
            try:
                with db() as c:support.answer(c,u['id'],request.form.get('id',''),request.form.get('answer',''))
            except ValueError as e:return page('<section>{{error}} <a href="/admin/support">돌아가기</a></section>',error=str(e)),400
            return redirect('/admin/support',303)
        with db() as c:rows=c.execute("SELECT t.*,u.email FROM v10_support t JOIN users u ON u.id=t.uid ORDER BY CASE WHEN t.status='open' THEN 0 ELSE 1 END,t.created DESC LIMIT 200").fetchall()
        return page('''<h1>1:1 문의 관리</h1>{% for r in rows %}<section><b>{{r.topic}} · {{r.email}} · {{r.status}}</b><p>{{r.created}}</p><p class="v10-message">{{r.message}}</p>{% if r.status=='open' %}<form method="post" class="v06-form">'''+F+'''<input type="hidden" name="id" value="{{r.id}}"><label>답변<textarea name="answer" required maxlength="2000"></textarea></label><button>답변 완료</button></form>{% else %}<p class="v10-message">{{r.answer}}</p>{% endif %}</section>{% else %}<section>접수된 문의가 없습니다.</section>{% endfor %}''',rows=rows)
