from datetime import date
from types import SimpleNamespace
import urllib.error
import pytest
import collector as c
import platform_cards as pc
from test_app import service  # noqa: F401

DAY = date(2026,12,17)
RP = """<a href="/pr/?id=123&amp;tracking=1"><p class="tit">[블로그] 식사권</p>
<p class="txt">저녁 식사 제공</p><p class="date"><em>D</em> - 4</p>신청 1,200 / 10명</a>"""
POP = """<div id="customCampListLOGS234"><span>블로그</span>방문형<h3>서울 맛집</h3>
<span>오늘 마감</span><span>식사 제공</span>신청 <strong>47</strong>/3명</div>"""
REVU = """<a href="/campaign/345"><p class="card-title ng-binding">[서울] 맛집</p>
<p class="card-desc">식사권</p>마감 임박 신청 130 / 5명</a>"""

def rows(n,html,dates=None):
    return pc.cards(n,c.SOURCES[n],html,DAY,dates or {})[0]

@pytest.mark.parametrize('name,html,path,deadline',[
    ('리뷰플레이스',RP,'pr/?id=123','2026-12-21'),
    ('포포몬',POP,'next/campaign/234','2026-12-17'),
    ('레뷰',REVU,'campaign/345','2026-12-17'),
    ])
def test_listing(name,html,path,deadline):
    cards=rows(name,html+html,{'345':DAY})
    assert len(cards)==1 and cards[c.SOURCES[name]+path]['deadline']==deadline

def test_never_enter_restricted_details(monkeypatch):
    urls=[]
    def fetch(url):
        urls.append(url)
        return 'User-agent: *\nDisallow: /pr' if url.endswith('robots.txt') else RP
    monkeypatch.setattr(c,'fetch',fetch)
    monkeypatch.setattr(c.time,'sleep',lambda _:None)
    base=c.SOURCES['리뷰플레이스']
    result,notes=c.scan('리뷰플레이스',base)
    assert urls==[base+'robots.txt',base] and notes.metrics['detail_attempts']==0
    assert result[0][4:6]==(10,1200)

def test_access_refusal(monkeypatch):
    urls=[]
    def fetch(url):
        urls.append(url)
        raise urllib.error.HTTPError(url,403,'Forbidden',{},None)
    monkeypatch.setattr(c,'fetch',fetch)
    with pytest.raises(urllib.error.HTTPError):
        c.scan('리뷰플레이스',c.SOURCES['리뷰플레이스'])
    assert urls==[c.SOURCES['리뷰플레이스']+'robots.txt']

def test_no_guessing():
    assert not rows('레뷰',REVU)
    assert not rows('레뷰',REVU,{'345':date(2026,12,16)})
    assert not rows('포포몬',POP.replace('오늘 마감','마감 임박'))
    assert not rows('리뷰플레이스',RP.replace('신청','마감'))
    assert not rows('리뷰플레이스',RP.replace('/pr/', 'https://example.test/pr/'))
    assert not rows('리뷰플레이스',RP.replace('D</em> - 4','D</em> - 1 오늘마감'))
    assert pc.revu_dates([dict(id=345,active=True,requestEndedOn='2026-12-17'),
                          dict(id=34,active=False,requestEndedOn='2026-12-17')])=={'345':DAY}

def test_request_boundary():
    def allow(host,target,method='GET',ok=True):
        r=SimpleNamespace(resource_type='xhr',url='https://'+target,method=method)
        return pc.allowed_request(host,r,lambda _:ok,lambda _:ok)
    endpoint='popomon.com'+pc.POPOMON_PATH
    assert allow('popomon.com',endpoint,'POST')
    assert not allow('popomon.com',endpoint,'POST',False)
    assert not allow('popomon.com',endpoint+'?other=1','POST')
    assert not allow('popomon.com','popomon.com/api_p/log/insertVisit','POST')
    target='api.weble.net/v1/campaigns/trending'
    assert allow('www.revu.net',target)
    assert not allow('www.revu.net',target,ok=False)
    assert not allow('www.revu.net',target,'POST')
    assert not allow('www.revu.net','api.weble.net/users')
    assert not allow('popomon.com',target)

def test_search_notice(service):
    with service.db() as db:
        db.execute('INSERT INTO collection_status(source,checked,status,count) VALUES(?,?,?,?)',
                   ('리뷰플레이스','2026-12-17T00:59:00+00:00','수집 보류: HTTPError HTTP 403',0))
    r=service.app.test_client().get('/external',query_string={'source':'리뷰플레이스'})
    text=r.get_data(as_text=True)
    assert r.status_code==200 and '리뷰플레이스 공식 홈에서 확인' in text and '원본 사이트 접근 제한' in text
    assert 'HTTPError' not in text

def test_retired_source(monkeypatch):
    monkeypatch.setattr(c,'fetch',lambda *a:pytest.fail('unexpected request'))
    assert '서울오빠' not in c.SOURCES
    with pytest.raises(ValueError):
        c.scan('서울오빠','https://www.seoulouba.co.kr/')

def test_archived_source_hidden(service):
    from test_app import login
    with service.db() as db:
        for source in ('서울오빠','레뷰'):
            db.execute('INSERT INTO external_campaigns(source,url,title,deadline,first_seen,last_seen) VALUES(?,?,?,?,?,?)',
                       (source,'https://example.test/'+source,source+' 모집','2099-01-01','2026-12-01','2026-12-01'))
        db.execute('INSERT INTO collection_status(source,checked,status,count) VALUES(?,?,?,?)',
                   ('서울오빠','2026-12-17','ok',1))
    client=service.app.test_client()
    login(client)
    assert client.get('/external',query_string={'source':'서울오빠'}).status_code==400
    for path in ('/external','/admin/collection','/admin/campaigns'):
        response=client.get(path)
        assert response.status_code==200
        assert '서울오빠' not in response.get_data(as_text=True)
    assert '레뷰 모집' in client.get('/external').get_data(as_text=True)
    with service.db() as db:
        assert db.execute('SELECT COUNT(*) AS n FROM external_campaigns').fetchone()['n']==2
