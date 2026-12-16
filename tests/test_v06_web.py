"""V0.6 Flask integration tests; CI executes on SQLite and PostgreSQL."""
from datetime import date,timedelta
import pytest
from test_app import service,token
from test_v05_web import member,post,html,campaign_data
import v05_store as s


def due():return (date.fromisoformat(s.today())+timedelta(days=7)).isoformat()

def offer(c,target,**changes):
    values=dict(receiver=target,title='V06 협업',message='협업 제안',reward='10000',due=due(),conditions='제품 리뷰')
    values.update(changes);return post(c,'/collaboration/offers',**values)

@pytest.mark.parametrize('path',['/collaboration','/collaboration/offers','/collaboration/jobs','/collaboration/calendar','/collaboration/discover','/collaboration/items','/collaboration/alerts','/collaboration/history','/collaboration/compare','/collaboration/offer/1','/collaboration/jobs/1'])
def test_guest(service,path):assert service.app.test_client().get(path).status_code==403

@pytest.mark.parametrize('role,plan',[('reviewer','FREE'),('reviewer','PRO'),('reviewer','PREMIUM'),('advertiser','FREE'),('advertiser','PRO'),('advertiser','PREMIUM')])
def test_views(service,role,plan):
    c,uid=member(service,'member@example.test',role,plan)
    for path in ('/collaboration','/collaboration/offers','/collaboration/jobs','/collaboration/calendar'):html(c,path)
    if role=='reviewer' and plan=='FREE':assert c.get('/collaboration/discover').status_code==302
    else:html(c,'/collaboration/discover')
    for path in ('/collaboration/items','/collaboration/alerts'):
        assert c.get(path).status_code==(403 if plan=='FREE' else 200)
    assert c.get('/collaboration/history').status_code==(403 if role=='reviewer' and plan!='PREMIUM' else 200)
    assert '/collaboration/jobs' in html(c,'/dashboard') or '/collaboration' in html(c,'/dashboard')


def test_direct_collaboration(service):
    a,aid=member(service,'a@example.test','advertiser','PRO');r,rid=member(service,'r@example.test','reviewer','PREMIUM');other,oid=member(service,'o@example.test','advertiser','PRO')
    html(a,f'/collaboration/offer/{rid}');assert offer(a,rid).status_code==302
    assert 'V06 협업' in html(r,'/collaboration/offers');assert 'V06 협업' not in html(other,'/collaboration/offers')
    with service.db() as db:pid=db.execute('SELECT id FROM proposals WHERE sender=?',(aid,)).fetchone()['id']
    assert post(other,'/collaboration/offers',pid=pid,action='수락').status_code==400
    response=post(r,'/collaboration/offers',pid=pid,action='수락');assert response.status_code==302
    path=response.headers['Location'];assert path.startswith('/collaboration/jobs/')
    assert other.get(path).status_code==404;assert 'SEO 원고 진단' in html(r,path)
    assert post(a,path,action='mission',title='콘텐츠 작성').status_code==302
    with service.db() as db:mid=db.execute('SELECT id FROM v06_missions').fetchone()['id']
    assert post(r,path,action='check',mid=mid,done='1').status_code==302
    assert post(r,path,action='submit',title='초안',url='https://example.test/first').status_code==302
    assert post(a,path,action='revision',note='수정 요청 내용').status_code==302
    assert '수정 요청 내용' in html(r,path)
    assert post(r,path,action='submit',title='최종본',url='https://example.test/final').status_code==302
    assert post(a,path,action='complete').status_code==302
    for c in (a,r):assert post(c,path,action='rate',stars=5,note='협업 후기').status_code==302
    assert post(r,path,action='rate',stars=5).status_code==400
    assert '최종본' in html(a,path);assert 'V06 협업' in html(r,'/collaboration/history');assert 'V06 협업' in html(a,'/collaboration/calendar')


def test_compare_and_filters(service):
    a,aid=member(service,'a@example.test','advertiser','PRO');f,fid=member(service,'f@example.test','advertiser','FREE');r,rid=member(service,'r@example.test','reviewer','PRO');private,pid=member(service,'p@example.test','reviewer','PREMIUM',public=0)
    assert f.get(f'/collaboration/compare?id={rid}').status_code==403
    assert '채널별 팔로워' in html(a,f'/collaboration/compare?id={rid}')
    assert a.get(f'/collaboration/compare?id={pid}').status_code==404
    assert a.get('/collaboration/discover?min_completed=1').status_code==403
    assert f.get('/collaboration/discover?mode=top').status_code==403
    assert '우수 리뷰어 기준' in html(a,'/collaboration/discover?mode=top')


def test_match_apply_and_revision_bridge(service):
    a,aid=member(service,'a@example.test','advertiser','PREMIUM');r,rid=member(service,'r@example.test','reviewer','PRO')
    assert post(a,'/campaign/new',**campaign_data()).status_code==302
    with service.db() as db:cid=db.execute('SELECT id FROM campaigns WHERE owner=?',(aid,)).fetchone()['id']
    base=f'/campaign/{cid}';assert post(r,base+'/apply',message='지원').status_code==302
    html(a,f'/match/{cid}');html(a,f'/collaboration/applicants/{cid}')
    assert post(a,base+'/applicants',reviewer=rid,status='selected').status_code==302
    assert post(r,base+'/review',title='초안',url='https://example.test/review').status_code==302
    with service.db() as db:jid=db.execute('SELECT id FROM v06_jobs WHERE cid=?',(cid,)).fetchone()['id']
    path=f'/collaboration/jobs/{jid}';assert post(a,path,action='revision',note='수정해주세요').status_code==302
    assert post(a,base+'/applicants',reviewer=rid,status='completed').status_code==400
    assert post(r,base+'/review',title='최종',url='https://example.test/revised').status_code==302
    assert post(a,base+'/applicants',reviewer=rid,status='completed').status_code==302
    assert '완료' in html(r,'/dashboard')


def test_keyword_alert_and_items(service):
    r,rid=member(service,'r@example.test','reviewer','PRO');other,oid=member(service,'o@example.test','reviewer','PRO')
    assert post(r,'/collaboration/items',kind='keyword',title='테스트화장품').status_code==302
    assert post(r,'/collaboration/items',action='preferences',minimum_reward='10000').status_code==302
    assert post(r,'/collaboration/items',kind='template',title='제안서',body='메시지').status_code==302
    with service.db() as db:
        db.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen,fee) VALUES(?,?,?,?,?,?,?)',('포블로그','https://example.test/offer','테스트화장품 공고',due(),s.today(),s.today(),20000))
        kid=db.execute("SELECT id FROM v06_items WHERE uid=? AND kind='keyword'",(rid,)).fetchone()['id']
    assert '테스트화장품 공고' in html(r,'/collaboration/alerts')
    assert '테스트화장품 공고' not in html(other,'/collaboration/alerts')
    assert post(other,'/collaboration/items',kind='keyword',id=kid,title='탈취',action='edit').status_code==400
    assert '테스트화장품' in html(r,'/collaboration/items');assert '탈취' not in html(r,'/collaboration/items')
    assert '외부 체험단 추천' in html(r,'/collaboration/discover')


def test_csrf_and_free_offer_limits(service):
    a,aid=member(service,'a@example.test','advertiser','FREE');r,rid=member(service,'r@example.test','reviewer','FREE')
    assert a.post('/collaboration/offers',data={'receiver':rid}).status_code==403
    assert offer(a,rid).status_code==400
    assert offer(r,aid).status_code==400
