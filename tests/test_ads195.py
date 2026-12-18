from test_app import service
from test_v05_web import html, member, post
from test_growth153 import setup_campaign
from test_organic190 import admin
import v05_store as s
import ads195


def listing(service):
    owner,path=setup_campaign(service)
    cid=int(path.split('/')[-1])
    with service.db() as c:
        uid=s.one(c,'SELECT owner FROM campaigns WHERE id=?',(cid,))['owner']
        aid=s.request_ad(c,uid,'뷰티',7,s.today())
        s.change_ad(c,aid,'active')
    return owner,path,'/ads/'+str(aid),aid


def test_ad_selection_and_attribution(service):
    owner,path,link,aid=listing(service)
    reviewer,_=member(service,'reader190@example.test','reviewer')
    with service.db() as c:
        assert ads195.cards(c,facet='/campaigns/region/seoul')[0]['id']==aid
        assert not ads195.cards(c,facet='/campaigns/region/incheon')
    for page in ['/','/research/apply','/campaigns']:
        assert link+path in html(reviewer,page)
    assert link+path not in html(reviewer,'/research/recruit')
    assert reviewer.get(link+'/campaign/99999').status_code==404
    assert reviewer.post(link+'/view').status_code==403
    assert post(owner,link+'/view').status_code==204
    for _ in range(2):
        assert post(reviewer,link+'/view').status_code==204
        assert reviewer.get(link+path).location==path
    assert post(reviewer,path+'/apply',message='신청').status_code==302
    report=html(owner,'/ads/results')
    assert '노출 1 · 클릭 1' in report and '공고 이동 1 · 신청 1' in report
    assert '/ads/preview?' in report
    assert '공고 이동 1' not in html(reviewer,'/ads/results')
    assert reviewer.get('/admin/ads/results').status_code==403


def test_management_and_ledger(service):
    owner,path,link,aid=listing(service)
    manager=admin(service)
    board='/admin/ads/results'
    assert post(owner,board,op='pause',aid=aid).status_code==403
    assert manager.post(board,data={'op':'pause','aid':aid}).status_code==403
    assert post(manager,board,op='pause',aid=aid).status_code==302
    assert link+path not in html(owner,'/')
    assert owner.get(link+'/visit').status_code==404
    assert post(manager,board,op='resume',aid=aid).status_code==302
    assert link+path in html(owner,'/')
    cap=dict(op='cap',role='advertiser',category='뷰티')
    assert post(manager,board,slots=4,**cap).status_code==400
    assert post(manager,board,slots=2,**cap).status_code==302
    with service.db() as c:
        assert s.ad_cap(c,'advertiser','뷰티')==2
        c.execute("INSERT INTO rl_ad_refs VALUES('adtest',?)",(aid,))
        c.execute("INSERT INTO rl_payments VALUES('test','adtest','test',42000,4000)")
        uid=s.one(c,"INSERT INTO users(name,role,public) VALUES('test','advertiser',1) RETURNING id")['id']
        s.request_ad(c,uid,'뷰티',7,s.today())
    assert post(manager,board,slots=1,**cap).status_code==409
    body=html(manager,board)
    assert '38,000원' in body and '공실 0' in body and '50.0%' in body
    with service.db() as c:
        s.change_ad(c,aid,'stopped')
    assert post(manager,board,op='resume',aid=aid).status_code==409


def test_rotation_and_repeat_filter(service):
    guest=service.app.test_client()
    guest.get('/')
    with service.db() as c:
        for cat in ('뷰티','뷰티','여행','맛집'):
            uid=s.one(c,"INSERT INTO users(name,role,public) VALUES(?,'advertiser',1) RETURNING id",(cat,))['id']
            aid=s.request_ad(c,uid,cat,7,s.today())
            s.change_ad(c,aid,'active')
        c.execute('INSERT INTO ad192_day(aid,day,views) VALUES(?,?,4)',(aid,s.today()))
        first=ads195.cards(c)
        assert len({a['category'] for a in first[:3]})==3
        assert first[2]['id']==aid
    view=f'/ads/{aid}/view'
    guest.environ_base['HTTP_USER_AGENT']='Googlebot'
    assert post(guest,view).status_code==204
    guest.environ_base['HTTP_USER_AGENT']='Mozilla/5.0'
    for _ in range(2):
        assert post(guest,view).status_code==204
    with service.db() as c:
        assert s.one(c,'SELECT views FROM ad192_day WHERE aid=?',(aid,))['views']==5
        c.execute('UPDATE users SET public=0 WHERE id=?',(uid,))
    assert post(guest,view).status_code==404
