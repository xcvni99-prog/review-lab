"""Approved V0.5 limits and price catalogue. No payment is initiated here."""
from datetime import datetime, timezone, timedelta
from decimal import Decimal, ROUND_HALF_UP

PLANS = ('FREE', 'PRO', 'PREMIUM')
CHANNELS = ('블로그', '유튜브', '인스타그램', '틱톡')
CATEGORIES = ('맛집','뷰티','패션','여행','생활','육아','IT·테크','반려동물','건강·운동','경제·재테크','문화·취미','기타')
PRICES = {'reviewer': (0,8900,10900), 'advertiser': (0,9900,11900)}
AD_PRICES = {'reviewer': {5:25000,7:33000,14:63000,30:129000}, 'advertiser': {7:42000,14:79000,30:159000}}
AD_DAILY = {'reviewer':5000,'advertiser':6000}
AD_SLOTS = {'reviewer':5,'advertiser':3}
DISCOUNTS = {'FREE':0,'PRO':3,'PREMIUM':5}
LIMITS = {'portfolio':(3,20,None),'campaign':(4,30,None),'template':(0,5,None),'brand':(1,5,None),'reviewer_proposal':(0,30,None),'advertiser_proposal':(5,100,500)}
KST = timezone(timedelta(hours=9))

def tier(plan):
    if plan not in PLANS: raise ValueError('잘못된 요금제')
    return PLANS.index(plan)

def limit(plan, feature): return LIMITS[feature][tier(plan)]

def allowed(plan, feature, current):
    cap = limit(plan,feature)
    return current >= 0 and (cap is None or current < cap)

def paid(plan): return tier(plan)>0

def premium(plan): return tier(plan)==2

def can_view_portfolio(role,plan,viewer_id,owner_id):
    return viewer_id==owner_id or (role=='advertiser' and paid(plan))

def ad_price(role,days,plan):
    base=AD_PRICES[role][days]
    return int((Decimal(base)*(100-DISCOUNTS[plan])/Decimal(10000)).quantize(Decimal('1'),rounding=ROUND_HALF_UP)*100)

def month_bounds(now=None):
    now=(now or datetime.now(KST)).astimezone(KST)
    start=now.replace(day=1,hour=0,minute=0,second=0,microsecond=0)
    end=start.replace(year=start.year+1,month=1) if start.month==12 else start.replace(month=start.month+1)
    return start.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),end.astimezone(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')

# Approved benefit catalogue. "기본" means the corresponding V0.5 baseline;
# later-stage benefits are explicitly labelled as planned until implemented.
REVIEWER_BENEFITS = (
 ('외부 체험단 통합검색 · 상세 필터 · 관심 공고','제공','제공','제공','V0.4'),
 ('자체 체험단 신청 · 신청 내역','제공','제공','제공','V0.5'),
 ('프로필 · 블로그/유튜브/인스타그램/틱톡','모두 등록','모두 등록','모두 등록','V0.5'),
 ('포트폴리오 (게시물·영상·릴스·클립)','3개','20개','무제한','V0.5'),
 ('광고주 검색','제공','제공','제공','V0.5'),
 ('미디어킷 생성','—','기본형','고급형','V0.5'),
 ('미디어킷 PDF','—','—','제공','V0.5'),
 ('신규 공고 · 원고료 공고 전용관','—','제공','제공','V0.5'),
 ('고액 원고료 전용관','—','—','제공','V0.5'),
 ('캠페인 진행 관리','기본','기본','기본','V0.5 기본 / V0.6 확장'),
 ('광고주 제안 수신 · 리뷰어 매칭 노출','—','일반','우선','V0.6'),
 ('광고주 맞춤 추천 · 맞춤 체험단 추천','—','제공','제공','V0.6'),
 ('광고주 직접 협업 제안','—','월 30건','무제한','V0.6'),
 ('리뷰어 서비스 패키지','—','3개','무제한','V0.6'),
 ('맞춤 체험단 적합도 분석','—','기본','상세','V0.6'),
 ('관심 키워드 등록','—','10개','무제한','V0.6'),
 ('모집 마감 · 관심 조건 일치 알림','—','제공','제공','V0.6'),
 ('체험단 일정 캘린더','기본','상세','상세','V0.6'),
 ('미션 체크리스트','—','제공','제공','V0.6'),
 ('제안서 템플릿','—','5개','무제한','V0.6'),
 ('광고주 재협업 관리','—','—','제공','V0.6'),
 ('활동 성과 · 원고료 수익 · 경쟁률 분석','기본','상세','고급','V0.7'),
 ('광고주 프로필 방문 내역','—','—','제공','V0.7'),
 ('내 프로필 조회 통계','—','기본','상세','V0.7'),
 ('월별 수익 보고서','—','제공','제공','V0.7'),
 ('수익 보고서 다운로드','—','—','제공','V0.7'),
 ('홍보 광고 (별도 결제)','정상 판매가','추가 3%','추가 5%','V0.5 신청 / V0.7 결제 연동'),
 ('유료 회원 전용 프로필 배지','—','PRO','PREMIUM','V0.5'),
 ('거래 중개 수수료','0%','0%','0%','정책'),
)
ADVERTISER_BENEFITS = (
 ('프로필 · 사업자 및 브랜드 정보','제공','제공','제공','V0.5'),
 ('월 체험단 공고 등록','4건','30건','무제한','V0.5'),
 ('공고당 모집 인원','무제한','무제한','무제한','V0.5'),
 ('리뷰어 검색 · 상세 프로필 · SNS 주소','제공','제공','제공','V0.5'),
 ('리뷰어 포트폴리오 열람','불가','가능','가능','V0.5'),
 ('관심 리뷰어 등록','무제한','무제한','무제한','V0.5'),
 ('관심 리뷰어 카테고리 분류 · 검색 · 정렬','제공','제공','제공','V0.5'),
 ('신청자 관리 · 선정 및 결과 관리','제공','제공','제공','V0.5'),
 ('브랜드 등록','1개','5개','무제한','V0.5'),
 ('공고 복제 · 예약 등록','—','제공','제공','V0.5'),
 ('공고 템플릿','—','5개','무제한','V0.5'),
 ('자체 체험단 공고 상단 우선 노출','—','—','제공','V0.5'),
 ('리뷰어 직접 협업 제안','월 5건','월 100건','월 500건','V0.6'),
 ('리뷰어 맞춤 추천','기본','정밀','고급','V0.6'),
 ('광고주 캠페인 패키지','—','5개','무제한','V0.6'),
 ('광고주 매칭 목록 노출','일반','일반','우선','V0.6'),
 ('콘텐츠 검토 · 수정 요청','제공','제공','제공','V0.6'),
 ('캠페인 진행 관리','기본','상세','고급','V0.6'),
 ('신규 가입 리뷰어 · 우수 리뷰어 전용 검색','—','제공','제공','V0.6'),
 ('리뷰어 상세 조건 필터','기본','상세','고급','V0.6'),
 ('리뷰어 비교 분석','—','최대 3명','최대 10명','V0.6'),
 ('리뷰어 활동 성과 분석 · 캠페인 적합도','—','기본','상세','V0.6'),
 ('공고 마감 및 미션 알림','—','제공','제공','V0.6'),
 ('리뷰어 일괄 협업 제안','—','최대 10명','최대 30명','V0.6'),
 ('신청자 자동 분류','—','제공','제공','V0.6'),
 ('우수 신청자 추천','—','—','제공','V0.6'),
 ('과거 협업 리뷰어 관리','기본','상세','상세','V0.6'),
 ('리뷰어 재협업 제안','—','제공','제공','V0.6'),
 ('캠페인 성과 분석','기본','상세','고급','V0.7'),
 ('캠페인 보고서 다운로드','—','제공','제공','V0.7'),
 ('관심을 보인 리뷰어 통계','—','—','제공','V0.7'),
 ('홍보 광고 (별도 결제)','정상 판매가','추가 3%','추가 5%','V0.5 신청 / V0.7 결제 연동'),
 ('유료 회원 전용 프로필 배지','—','PRO','PREMIUM','V0.5'),
 ('거래 중개 수수료','0%','0%','0%','정책'),
)
