import pytest
from test_app import service
from test_v05_web import member, post, html
from v05_policy import PLANS

@pytest.mark.parametrize('path',['/terms','/privacy','/refund-policy','/guide','/plans'])
def test_public_pages(service,path):
    body=html(service.app.test_client(),path)
    assert 'v10-menu-toggle' in body and '/refund-policy' in body

@pytest.mark.parametrize('role',['reviewer','advertiser'])
@pytest.mark.parametrize('plan',PLANS)
def test_role_matrix(service,role,plan):
    c,_=member(service,'matrix@example.test',role,plan)
    for path in ['/dashboard','/profile','/billing','/ads','/performance','/collaboration','/collaboration/offers','/collaboration/jobs','/collaboration/calendar','/support']:
        html(c,path)
    for path in ['/admin/support','/admin/payment-events','/admin/members','/admin/operations']:
        assert c.get(path).status_code==403
    for path in ['/mediakit','/reviewer/opportunities']:
        assert c.get(path).status_code==(200 if role=='reviewer' and plan!='FREE' else 403)
    assert c.get('/campaign/templates').status_code==(200 if role=='advertiser' and plan!='FREE' else 403)
    assert c.get('/performance/csv').status_code==(200 if plan=='PREMIUM' or role=='advertiser' and plan=='PRO' else 403)
    assert c.get('/collaboration/alerts').status_code==(200 if plan!='FREE' else 403)

def test_support_web_isolation(service):
    a,uid=member(service,'owner@example.test','reviewer');b,_=member(service,'other@example.test','advertiser');admin,_=member(service,'admin@example.test','reviewer')
    assert service.app.test_client().get('/support').status_code==403
    assert a.post('/support',data={'topic':'기타','message':'x'}).status_code==403
    assert post(a,'/support',topic='결제·환불',message='<script>secret</script>').status_code==303
    assert '&lt;script&gt;secret&lt;/script&gt;' in html(a,'/support')
    assert 'secret' not in html(b,'/support')
    assert b.get('/admin/support').status_code==403
    with service.db() as db:ident=db.execute('SELECT id FROM v10_support WHERE uid=?',(uid,)).fetchone()['id']
    assert post(b,'/admin/support',id=ident,answer='bad').status_code==403
    assert post(admin,'/admin/support',id=ident,answer='확인 완료').status_code==303
    assert '확인 완료' in html(a,'/support') and '확인 완료' not in html(b,'/support')
