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
 assert client.post('/register',data=dict(csrf=token(client),email=email,password='testpass123',name='테스트',role=role)).status_code==302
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
