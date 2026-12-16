import pytest
from test_app import service
from test_v05_web import member,post,html
@pytest.mark.parametrize('path',['/billing','/performance','/reports','/admin/billing','/admin/operations','/admin/reports','/performance/csv'])
def test_guest(service,path):assert service.app.test_client().get(path).status_code==403
def test_billing(service):
    c,uid=member(service,'bill@example.test','reviewer','FREE');html(c,'/billing');html(c,'/performance');html(c,'/reports')
    assert post(c,'/billing/order',plan='PRO').status_code==302
    with service.db() as db:
        r=db.execute('SELECT * FROM v07_orders WHERE uid=?',(uid,)).fetchone();assert r['amount']==8900;assert r['status']=='pending'
    assert c.get('/admin/billing').status_code==403
    assert c.get('/performance/csv').status_code==403
    assert post(c,'/billing/cancel',id=r['id']).status_code==302
