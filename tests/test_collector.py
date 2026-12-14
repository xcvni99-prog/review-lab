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
