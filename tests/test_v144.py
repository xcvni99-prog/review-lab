from urllib.parse import parse_qs, urlsplit
import pytest
from test_app import service, login, token  # noqa: F401
from v111_search import normalize, chips
import v140_store as store

def test_regions_and_zero():
    filters=normalize(dict(region='서울',fee_min='0',view='list',paid_only='1'))
    filters['page']=9
    links={label:parse_qs(urlsplit(url).query) for label,url in chips(filters)}
    assert 'page' not in links['지역 서울']
    assert links['지역 서울']['view']==['list']
    assert 'fee_min' not in links['최소 원고료 0원']
    assert links['지역 서울']['paid_only']==['1']

def test_search(service):
    c=service.app.test_client()
    html=c.get('/external',query_string={'q':'<b>키워드</b>','fee_min':'30000'}).get_data(as_text=True)
    assert '최소 원고료 30,000원 해제' in html and '&lt;b&gt;' in html
    assert c.get('/static/v144.js').status_code==200
    assert c.get('/static/v144.css').status_code==200

def test_activity(service):
    client=service.app.test_client()
    login(client)
    with client.session_transaction() as ss:
        uid=ss['uid']
    with service.db() as c:
        pid=store.save(c,uid,dict(title='테스트 글',body='본문입니다'))
        store.save(c,uid,dict(title='작성중인글',body='쉿'),draft=True)
        store.comment(c,uid,pid,'댓글 예시')
        store.react(c,uid,pid,'save')
    for kind,title in [('all','댓글 예시'),('save','테스트 글'),('draft','작성중인글'),('comment','댓글 예시'),('badge','활동 배지')]:
        html=client.get('/community/activity?kind='+kind+'&period=7').get_data(as_text=True)
        assert title in html
        if kind=='comment':
            assert '#comment-' in html
    admin=client.get('/admin/community?days=7').get_data(as_text=True)
    assert '테스트 글' in admin and '작성중인글' not in admin and '댓글 1건' in admin
    assert '테스트 글' not in client.get('/admin/community?q=absent').get_data(as_text=True)
    other=service.app.test_client()
    login(other,'other@example.test')
    assert '작성중인글' not in other.get('/community/activity').get_data(as_text=True)
    assert other.get('/admin/community').status_code==403
    with service.db() as c:
        c.execute("UPDATE community_posts SET state='hidden' WHERE id=?",(pid,))
    for kind in ('save','comment','all'):
        assert '테스트 글' not in client.get('/community/activity?kind='+kind).get_data(as_text=True)

def test_editor(service):
    c=service.app.test_client()
    login(c)
    page=c.get('/community/new').get_data(as_text=True)
    for n in (1,3,7,14):
        assert f'>{n}일</button>' in page
    res=c.post('/community/new',data=dict(csrf=token(c),title='기억할 제목',body='<script>example</script>',board='social',link='http://example.test'))
    assert res.status_code==400 and '기억할 제목' in res.get_data(as_text=True)
    assert '&lt;script&gt;example' in res.get_data(as_text=True)

@pytest.mark.parametrize('role',['advertiser','guest'])
def test_private_timeline(service,role):
    c=service.app.test_client()
    if role=='advertiser':
        login(c,'brand@example.test',role)
    assert c.get('/community/activity').status_code in (302,403)

def test_pages(service):
    from v144_community import dashboard
    with service.db() as c:
        for i in range(22):
            c.execute('INSERT INTO community_audit VALUES(?,?,?,?,?)',(str(i),1,'test',str(i),store.stamp()))
        page=dashboard(c,{'audit':'2','q':'test'})
        assert len(page['audit'])==2 and 'q=test' in page['pages']['audit']['prev']
        assert not page['pages']['audit']['next']


def test_saved_tab_and_district():
    from v12_regions import REGIONS
    region=next(k for k,v in REGIONS.items() if v)
    filters=normalize(dict(region=region,district=REGIONS[region][0],tab='saved',status='expired'))
    links=dict(chips(filters))
    assert 'district=' not in links['지역 '+region]
    assert 'status=' not in links['관심 공고']
    assert 'tab=saved' in links['모집 종료']

def test_moderation_stats(service):
    from v144_community import dashboard
    c=service.app.test_client()
    login(c)
    with c.session_transaction() as ss:
        uid=ss['uid']
    with service.db() as db:
        pid=store.save(db,uid,dict(title='질문',body='내용'))
        store.comment(db,uid,pid,'본인 댓글')
        store.moderate(db,uid,'limit',str(uid),dict(days='1'))
        db.execute("INSERT INTO community_reports VALUES(?,?,?,?,?,?,?)",('report',uid,'post',pid,'사유','pending','2001-01-01'))
        data=dashboard(db,{'days':'7'})
        assert data['active']==data['newcomers']==data['restricted']==1
        assert data['pending']==data['stale']==1
        assert data['replies']['responded']==0 and len(data['periods'])==2
        assert not data['reasons']
