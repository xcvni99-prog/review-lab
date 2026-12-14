import datetime as dt
import collector as c

def test_deadline():
 assert c.deadline('모집 기간 2026-12-01 ~ 2026-12-20',dt.date(2026,12,14))=='2026-12-20'

def test_expired():
 assert c.deadline('모집 기간 2026-12-01 ~ 2026-12-10',dt.date(2026,12,14)) is None

def test_promotion():
 assert c.promotional('포블로그 파트너스 포스팅 이벤트')
 assert not c.promotional('맛집 체험단')

def test_detail():
 assert c.detail('포블로그','https://4blog.net/campaign/123')
 assert not c.detail('포블로그','https://4blog.net/list/all')

def test_parser():
 assert c.parse('<a href="/campaign/123">맛집</a>').links==[('/campaign/123','맛집')]

def test_canonical():
 assert c.canonical('https://4blog.net/','/campaign/123#x')=='https://4blog.net/campaign/123'

def test_relative_and_pair():
 assert c.platform_deadline('리뷰노트','10일 남음',dt.date(2026,12,14))=='2026-12-24'
 p=c.parse('<title>테스트</title>')
 result=c.metadata('테스트','신청 28 / 2','',p,'https://example.org')
 assert result[1:3]==(2,28)

def test_point_not_cash():
 p=c.parse('')
 extra=c.metadata('테스트','구매형 100,000 P','',p,'https://example.org')
 result=c.enrich('리뷰노트','테스트','구매형 100,000 P','',extra)
 assert result[4] is None and '100,000 포인트' in result[3] and result[-1]=='구매형'

def test_public_query_detail():
 assert c.detail('서울오빠','https://www.seoulouba.co.kr/campaign/?c=292898')
 assert not c.detail('서울오빠','https://www.seoulouba.co.kr/campaign/?cat=377')
 assert c.detail('리뷰플레이스','https://reviewplace.co.kr/pr/?id=325615')
 assert not c.detail('리뷰플레이스','https://reviewplace.co.kr/pr/?ct1=제품')

def test_seoul_recruitment_dates():
 assert c.platform_deadline('서울오빠','크리에이터 모집 26-12-08 ~ 26-12-14',dt.date(2026,12,14))=='2026-12-14'
