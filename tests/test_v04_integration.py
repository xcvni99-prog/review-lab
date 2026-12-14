import datetime as dt
import json
from pathlib import Path
import sqlite3
import ast
import pytest
import collector as c
from cloudreview import campaign_fields
from collection_store import save_collection
from external_query import build_query

TODAY=dt.date(2026,12,14)
ROOT=Path(__file__).resolve().parents[1]
HEADERS=json.loads((ROOT/'tests/fixtures/cloudreview_headers.json').read_text())
EXPECTED=['2단 서랍형 계란 보관함','흑돼지고추장주물럭 940g','그릭요거트 300g','철판 양념쭈꾸미 SET','춘천닭갈비 1kg','씨없는 포도 1kg','부산가구아울렛 홍보 기자단(검색보너스 1만원)','울산 언양 밥집 기자단(검색보너스 5천원)','르노코리아 해운대 대리점 김규웅 팀장님 홍보 기자단(검색보너스 추가 1만원)','울산가구거리 기자단 모집(검색보너스 1만원 있음)','양산가구단지 기자단모집(키워드보너스 1만원 추가)','부산리퍼브가구매장 기자단모집(키워드보너스 1만원 추가)']

@pytest.mark.parametrize('header,expected',list(zip(HEADERS,EXPECTED)))
def test_cloud_actual_header(header,expected):
 p=c.parse('<title>클라우드리뷰</title><div>'+header['text']+'</div>')
 text=' '.join(p.text)
 title=c.campaign_title('클라우드리뷰',p,header['offer'])
 assert title==expected
 assert c.detail_deadline('클라우드리뷰',text,header['offer'],TODAY)==header['deadline']
 extra=c.enrich('클라우드리뷰',title,header['offer'],text,c.metadata(title,header['offer'],text,p,header['url']))
 assert extra[1] and extra[2] is not None and extra[3]
 assert header['offer'] in extra[3]
 assert extra[4] is None  # actual samples show product value or point reward, not verified cash
 assert extra[-1] in ('배송형','기자단','방문형')

def test_cloud_unverified_and_expired():
 assert not campaign_fields('로그인 회원가입','상품 제공')
 assert c.detail_deadline('클라우드리뷰','모집 기간 26.11.30~26.12.10일','D-6',TODAY) is None

def test_cloud_scan_recorded(monkeypatch,db):
 # Full scan and persistence path against recorded public headers; no network.
 class Clock(dt.datetime):
  @classmethod
  def now(cls,tz=None):return cls(2026,12,14,12,tzinfo=tz)
 monkeypatch.setattr(c.dt,'datetime',Clock)
 monkeypatch.setattr(c.time,'sleep',lambda _:None)
 monkeypatch.delenv('COLLECT_BROWSER',raising=False)
 base=c.SOURCES['클라우드리뷰']
 pages={h['url']: '<title>클라우드리뷰</title><div>'+h['text']+'</div>' for h in HEADERS}
 listing=''.join(f'<a href="{h["url"]}">{h["offer"]}</a>' for h in HEADERS)
 def fetch(url):
  if url.endswith('/robots.txt'):return 'User-agent: *\nDisallow:'
  return pages.get(url,listing)
 monkeypatch.setattr(c,'fetch',fetch)
 rows,notes=c.scan('클라우드리뷰',base)
 assert len(rows)==12 and len({r[0] for r in rows})==12
 assert notes.metrics['valid']==12 and notes.metrics['detail_access']==12
 return_rows=rows
 assert all(r[1] in EXPECTED for r in return_rows)
 now="2026-12-14T01:00:00+00:00"
 _,first=save_collection(db,"클라우드리뷰",now,rows,"replay",1,{})
 _,repeat=save_collection(db,"클라우드리뷰",now,rows,"replay",1,{})
 assert first["new"]==12 and repeat["new"]==0 and repeat["updated"]==12
 assert db.execute("SELECT COUNT(*) FROM external_campaigns").fetchone()[0]==12

@pytest.fixture
def db():
 # Use the exact schema SQL constants in app.py, without importing Flask.
 conn=sqlite3.connect(':memory:');conn.row_factory=sqlite3.Row
 tree=ast.parse((ROOT/'app.py').read_text())
 for node in ast.walk(tree):
  if isinstance(node,ast.Constant) and isinstance(node.value,str) and node.value.startswith('CREATE TABLE IF NOT EXISTS ') and '); CREATE TABLE' not in node.value:
   conn.execute(node.value)
 for node in ast.walk(tree):
  if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='columns' for t in node.targets):
   for col in ast.literal_eval(node.value):conn.execute('ALTER TABLE external_campaigns ADD COLUMN '+col)
 yield conn
 conn.close()

def row(i,title='서울 식당',date='2026-12-20',capacity=3,applicants=2,fee=1000,benefit='5만원 식사권',region='서울',kind='방문형'):
 return ('https://4blog.net/campaign/'+str(i),title,date,'',capacity,applicants,benefit,fee,region,'블로그',kind)

def store(db,rows,now='2026-12-14T01:00:00+00:00'):
 return save_collection(db,'포블로그',now,rows,'수집 성공',1,{'reason':'테스트'})

def query(db,**kw):
 options=dict(today=TODAY,q='',source='',region='',channel='',kind='',tab='all',mode='all',status='active',uid=None);options.update(kw)
 sql,args,order=build_query(**options)
 return [dict(r) for r in db.execute(sql+' ORDER BY '+order,args)]

def test_save_duplicate_update_and_preserve(db):
 _,report=store(db,[row(1),row(1),row(2)])
 assert report['new']==2 and report['updated']==0
 db.execute('UPDATE external_campaigns SET hidden=1 WHERE url=?',(row(1)[0],))
 db.execute('INSERT INTO external_favorites VALUES(?,?)',(7,row(1)[0]))
 _,report=store(db,[row(1,title='수정',capacity=None,applicants=None,fee=None,benefit='',region='',kind='')],now='2026-12-15T01:00:00+00:00')
 assert report['new']==0 and report['updated']==1
 old=db.execute('SELECT * FROM external_campaigns WHERE url=?',(row(1)[0],)).fetchone()
 assert old['title']=='수정' and old['hidden']==1 and old['capacity']==3 and old['benefit']=='5만원 식사권'
 assert old['first_seen']=='2026-12-14T01:00:00+00:00'
 assert db.execute('SELECT COUNT(*) FROM external_campaigns').fetchone()[0]==2
 assert db.execute('SELECT COUNT(*) FROM external_favorites').fetchone()[0]==1
 assert db.execute('SELECT COUNT(*) FROM collection_details').fetchone()[0]==2
 store(db,[]);assert db.execute('SELECT COUNT(*) FROM external_campaigns').fetchone()[0]==2

def test_search_filters_and_order(db):
 store(db,[row(1,title='서울 맛집',fee=1000,applicants=1),row(2,title='서울 맛집 2',fee=3000,applicants=9),row(3,title='제주 식당',fee=None,region='제주',kind='배송형'),row(4,title='종료 공고',date='2026-12-10'),row(5,title='회원가입 이벤트'),row(6,title='할인 10%',region='제주')])
 assert [r['url'] for r in query(db,q='서울 식사권',source='포블로그',region='서울',channel='블로그',kind='방문형',mode='fee')]==[row(2)[0],row(1)[0]]
 assert query(db,q='서울 맛집',mode='ratio')[0]['url']==row(1)[0]
 assert [r['url'] for r in query(db,q='%')]==[row(6)[0]]
 assert [r['url'] for r in query(db,tab='paid',q='서울 맛집',mode='fee')]==[row(2)[0],row(1)[0]]
 assert all(r['url'] not in (row(4)[0],row(5)[0]) for r in query(db))
 db.execute('INSERT INTO external_favorites VALUES(?,?)',(7,row(4)[0]))
 assert query(db,tab='saved',status='expired',uid=7)[0]['url']==row(4)[0]
 assert not query(db,tab='saved',status='all',uid=8)
