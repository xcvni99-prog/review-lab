from test_app import service,token,login
from test_v05_web import member
import v05_store as s

def test_search_presets_http(service):
    c=service.app.test_client();c.get('/external');assert c.post('/external/search-presets',data=dict(csrf=token(c),name='test',action='save')).status_code==403
    login(c,'one@example.test');c.get('/external')
    r=c.post('/external/search-presets',data=dict(csrf=token(c),name='서울',action='save',q='서울',fee_min='10000',view='list'))
    assert r.status_code==303 and 'fee_min=10000' in r.location
    assert '서울' in c.get('/external').get_data(as_text=True)
    other=service.app.test_client();login(other,'two@example.test');other.get('/external')
    assert other.post('/external/search-presets',data=dict(csrf=token(other),name='서울',action='load')).status_code==404
    assert c.post('/external/search-presets',data=dict(name='서울',action='delete')).status_code==403
    assert c.post('/external/search-presets',data=dict(csrf=token(c),name='서울',action='delete')).status_code==303
    assert c.get('/external?fee_min=abc').status_code==400

def test_preview_http(service):
    c,uid=member(service,'preview@example.test','reviewer')
    r=c.get('/ads/preview',query_string=dict(category='뷰티',starts=s.today(),days=7))
    assert r.status_code==200 and '33,000원' in r.get_data(as_text=True)
    with service.db() as db:assert db.execute('SELECT COUNT(*) AS n FROM v05_ads').fetchone()['n']==0
    assert c.get('/ads/preview?category=bad').status_code==400
    assert service.app.test_client().get('/ads/preview').status_code==403
