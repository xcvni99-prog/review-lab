import os
import importlib
import pytest

@pytest.fixture
def service(tmp_path,monkeypatch):
 monkeypatch.setenv('DB_PATH',str(tmp_path/'test.db'))
 monkeypatch.setenv('SECRET_KEY','test-only')
 monkeypatch.setenv('ADMIN_EMAILS','admin@example.test')
 if os.environ.get('CI')=='true' and os.environ.get('TEST_POSTGRES_URL')=='postgresql://reviewtest:reviewtest@127.0.0.1:5432/reviewtest':
  monkeypatch.setenv('DATABASE_URL',os.environ['TEST_POSTGRES_URL'])
  import psycopg
  with psycopg.connect(os.environ['TEST_POSTGRES_URL']) as conn:
   conn.execute('DROP SCHEMA public CASCADE');conn.execute('CREATE SCHEMA public')
 else:monkeypatch.delenv('DATABASE_URL',raising=False)
 import app
 importlib.reload(app)
 app.app.config.update(TESTING=True)
 return app

def token(client):
 with client.session_transaction() as s:return s['csrf']

def login(client,email='admin@example.test',role='reviewer'):
 client.get('/register')
 assert client.post('/register',data=dict(csrf=token(client),email=email,password='testpass123',name='테스트',role=role,business='테스트 업체',industry='뷰티',phone='01012345678')).status_code==302
 assert client.post('/login',data=dict(csrf=token(client),email=email,password='testpass123')).status_code==302
 client.get('/')

@pytest.mark.parametrize('path',['/','/external','/plans','/guide','/login','/register','/reviewers','/advertiser'])
def test_public(service,path):
 assert service.app.test_client().get(path).status_code==200

@pytest.mark.parametrize('path',['/profile','/admin/collection','/admin/campaigns','/campaign/new'])
def test_guest_denied(service,path):
 assert service.app.test_client().get(path).status_code==403

def test_admin(service):
 c=service.app.test_client();login(c)
 for path in ['/admin/collection','/admin/campaigns','/profile']:
  assert c.get(path).status_code==200
 assert '공고 관리' in c.get('/').get_data(as_text=True)
 assert c.post('/admin/source',data={'csrf':token(c),'source':'포블로그','enabled':'0'}).status_code==303
 with service.db() as db:assert db.execute('SELECT enabled FROM collection_settings WHERE source=?',('포블로그',)).fetchone()['enabled']==0

def test_nonadmin(service):
 c=service.app.test_client();login(c,'user@example.test')
 assert c.get('/admin/campaigns').status_code==403
 assert 'ADMIN · 관리자' not in c.get('/').get_data(as_text=True)
 assert c.post('/admin/source',data={'csrf':token(c),'source':'포블로그','enabled':'0'}).status_code==403

def test_hide_restore(service):
 c=service.app.test_client();login(c)
 url='https://4blog.net/campaign/123'
 with service.db() as db:db.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen) VALUES(?,?,?,?,?,?)',('포블로그',url,'테스트공고','2099-01-01','2026-01-01','2026-01-01'))
 assert '테스트공고' in c.get('/external?q=테스트공고').get_data(as_text=True)
 for hidden in ('1','0'):
  assert c.post('/admin/campaigns',data={'csrf':token(c),'url':url,'hidden':hidden}).status_code==303
  assert ('테스트공고' in c.get('/external').get_data(as_text=True))==(hidden=='0')
 assert c.post('/admin/campaigns',data={'url':url,'hidden':'1'}).status_code==403

def test_bad_number(service):
 c=service.app.test_client();login(c)
 assert c.post('/profile',data=dict(csrf=token(c),category='맛집',channel='블로그',region='서울',visitors='abc')).status_code==400

def test_campaign(service):
 c=service.app.test_client();login(c,'advertiser@example.test','advertiser')
 assert c.get('/campaign/new').status_code==200
 assert c.post('/campaign/new',data=dict(csrf=token(c),title='신규공고',category='맛집',channel='블로그',region='서울',minimum='0',reward='1000',capacity='2')).status_code==302
 assert '신규공고' in c.get('/').get_data(as_text=True)
 assert c.get('/campaign/1').status_code==200
 assert c.get('/match/1').status_code==200

def test_favorite_and_sort(service):
 c=service.app.test_client();login(c)
 url='https://4blog.net/campaign/123'
 with service.db() as db:db.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen,fee,capacity,applicants) VALUES(?,?,?,?,?,?,?,?,?)',('포블로그',url,'관심테스트','2099-01-01','2026-01-01','2026-01-01',1000,2,1))
 assert c.post('/external/favorite',data={'csrf':token(c),'url':url}).status_code==303
 assert '관심테스트' in c.get('/external?tab=saved&mode=ratio').get_data(as_text=True)
 assert c.get('/external?mode=fee').status_code==200
 other=service.app.test_client();login(other,'other@example.test')
 assert '관심테스트' not in other.get('/external?tab=saved').get_data(as_text=True)
 assert c.post('/external/favorite',data={'csrf':token(c),'url':url,'remove':'1'}).status_code==303
 assert '관심테스트' not in c.get('/external?tab=saved').get_data(as_text=True)
 assert c.post('/external/favorite',data={'url':url}).status_code==403


def test_v04_integrated_search_and_collection(service):
 from collection_store import save_collection
 c=service.app.test_client();login(c)
 url='https://cloudreview.co.kr/campaign/detail/123'
 expired='https://cloudreview.co.kr/campaign/detail/124'
 now='2026-12-14T01:00:00+00:00'
 rows=[(url,'통합검증 공고','2099-01-01','',4,2,'식사권',1000,'서울','블로그','방문형'),(expired,'종료검증 공고','2000-01-01','',None,None,'',None,'','','')]
 with service.db() as db:
  _,first=save_collection(db,'클라우드리뷰',now,rows,'수집 성공',1,{'reason':'실제 저장 검증','candidates':2,'valid':2,'detail_access':2,'list_access':1})
  _,second=save_collection(db,'클라우드리뷰',now,rows,'수집 성공',1,{'reason':'실제 저장 검증','candidates':2,'valid':2,'detail_access':2,'list_access':1})
  assert first['new']==2 and second['new']==0 and second['updated']==2
  assert db.execute('SELECT COUNT(*) AS n FROM external_campaigns').fetchone()['n']==2
  uid=db.execute('SELECT id FROM users WHERE email=?',('admin@example.test',)).fetchone()['id']
  db.execute('INSERT INTO external_favorites(uid,url) VALUES(?,?)',(uid,expired))
 page=c.get('/external?q=서울+식사권&source=클라우드리뷰&kind=방문형&mode=fee').get_data(as_text=True)
 assert '통합검증 공고' in page and '종료검증 공고' not in page
 assert '종료검증 공고' in c.get('/external?tab=saved&status=expired').get_data(as_text=True)
 response=c.post('/external/favorite',data={'csrf':token(c),'url':url,'filter_q':'식사권','filter_source':'클라우드리뷰','filter_mode':'fee'})
 assert response.status_code==303 and 'mode=fee' in response.location and 'q=' in response.location
 report=c.get('/admin/collection').get_data(as_text=True)
 assert '최근 수집 진단' in report and '실제 저장 검증' in report
 missing=c.get('/admin/campaigns?state=incomplete').get_data(as_text=True)
 assert '종료검증 공고' in missing and '통합검증 공고' not in missing
