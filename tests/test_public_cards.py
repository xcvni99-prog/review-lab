import datetime as dt
import collector as c
from public_cards import extract_cards
TODAY=dt.date(2026,12,14)
def cards(html,name='리뷰노트'):
 return extract_cards(html,name,c.SOURCES[name],c.canonical,c.detail,TODAY)

def test_reviewnote_card():
 html='<div><article><img src="/a.jpg"><span>방문형</span><a href="/campaigns/123">[경기/부천시] 테스트식당</a><p>5만원 식사권</p><p>50,000 P</p><span>10 일 남음</span><span>신청 11 / 2</span></article><article><a href="/campaigns/456">다른공고</a><span>오늘마감</span><span>신청 0 / 3</span></article></div>'
 rows=cards(html);assert len(rows)==2
 r=rows[c.SOURCES['리뷰노트']+'campaigns/123'];assert (r['deadline'],r['applicants'],r['capacity'])==('2026-12-24',11,2);assert '5만원 식사권' in r['benefit']

def test_no_neighbor_data():
 assert not cards('<div><a href="/campaigns/123">A공고</a><a href="/campaigns/456">B공고</a><span>10일 남음 신청 1 / 2</span></div>')

def test_mibl_card():
 rows=cards('<a href="/campaign/321"><h3>테스트식당</h3><p>4만원 식사권</p><p>D-Day</p><span>신청 33명 / 모집 5명</span></a>','미블');assert len(rows)==1
 r=next(iter(rows.values()));assert r['title']=='테스트식당' and r['deadline']=='2026-12-14' and r['capacity']==5

def test_closed_and_missing_count():
 assert not cards('<article><a href="/campaigns/1">공고 제목</a><p>모집 종료 10일 남음 신청 1 / 2</p></article>')
 assert not cards('<article><a href="/campaigns/1">공고 제목</a><p>10일 남음</p></article>')

def test_cloud_path_and_dates():
 assert c.detail('클라우드리뷰','https://cloudreview.co.kr/campaign/detail/263537')
 assert c.platform_deadline('클라우드리뷰','모집 기간 26.12.10~26.12.20일',TODAY)=='2026-12-20'
 assert c.platform_deadline('클라우드리뷰','모집 기간 26.07.27~26.08.09일',TODAY) is None

def test_diagnostics_only_selected(monkeypatch,tmp_path):
 monkeypatch.chdir(tmp_path);monkeypatch.setenv('COLLECT_DIAGNOSTIC_SOURCES','리뷰노트,미블');seen=[]
 def scan(name,base):seen.append(name);return [],[]
 monkeypatch.setattr(c,'scan',scan);c.diagnose();assert set(seen)=={'리뷰노트','미블'}

def test_public_scan_does_not_visit_login_details(monkeypatch):
 monkeypatch.delenv('COLLECT_BROWSER',raising=False)
 monkeypatch.setattr(c.time,'sleep',lambda n:None)
 base=c.SOURCES['리뷰노트'];seen=[]
 def fetch(url):
  seen.append(url)
  if url.endswith('/robots.txt'):return 'User-agent: *\nDisallow: /campaigns/456'
  assert '/campaigns/123' not in url and '/campaigns/456' not in url
  return '<article><a href="/campaigns/123">첫 공고</a><p>식사권</p><p>10일 남음</p><p>신청 1 / 2</p></article><article><a href="/campaigns/456">제한 공고</a><p>10일 남음</p><p>신청 1 / 2</p></article>'
 monkeypatch.setattr(c,'fetch',fetch)
 rows,errors=c.scan('리뷰노트',base)
 assert len(rows)==1 and rows[0][0].endswith('/123')
 assert rows[0][4:6]==(2,1)
