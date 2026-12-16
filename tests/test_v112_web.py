import pytest
from test_app import service,login
from test_v05_web import member,post,campaign_data,html

@pytest.mark.parametrize('path',['/dashboard','/dashboard/details','/campaign/manage','/collaboration/jobs','/admin/operations'])
def test_workspace_guests(service,path):
    assert service.app.test_client().get(path).status_code==403

def test_workspace_roles(service):
    a,aid=member(service,'a112@example.test','advertiser');r,rid=member(service,'r112@example.test','reviewer');other,oid=member(service,'o112@example.test','advertiser')
    assert post(a,'/campaign/new',**campaign_data(title='V112 private campaign')).status_code==302
    assert 'V112 private campaign' in html(a,'/campaign/manage')
    assert 'V112 private campaign' in html(a,'/dashboard')
    assert 'V112 private campaign' not in html(other,'/campaign/manage')
    assert r.get('/campaign/manage').status_code==403
    assert a.get('/admin/operations').status_code==403
    assert '기존 활동' in html(a,'/dashboard')
    assert html(a,'/dashboard/details')
    for c in (a,r):
        assert '제출 기한 경과' in html(c,'/collaboration/jobs?state=overdue')
        assert '받은 대기 제안' in html(c,'/collaboration/offers?direction=in')
    admin=service.app.test_client();login(admin)
    assert '처리 대기 업무' in html(admin,'/admin/operations')
