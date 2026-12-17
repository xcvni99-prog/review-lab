from test_app import service, token
from test_v05_web import member, campaign_data, post, html
import direct150


def test_direct_flow(service):
    a, uid = member(service,'owner150@example.test','advertiser')
    assert 'wizard150' in html(a,'/campaign/new')
    assert '4건' in html(a,'/campaign/new')
    response = post(a,'/campaign/new',**campaign_data(title='서울 직접모집150'))
    path = response.location.split('?')[0]
    assert path.startswith('/campaign/')
    guest = service.app.test_client()
    assert 'wizard150' in html(guest,'/campaign/start')
    assert guest.post('/campaign/new',data={'csrf':token(guest)}).status_code == 403
    for url in ('/', '/direct','/external?q=서울'):
        assert '서울 직접모집150' in html(guest,url)
    assert '서울 직접모집150' not in html(guest,'/external?q=제주')
    assert '신규 모집' in html(guest,'/direct')
    assert 'QR코드' in html(guest,path)
    assert guest.get(path+'/qr.svg').mimetype == 'image/svg+xml'
    assert post(a,path+'/close').status_code in (302,303)
    assert '서울 직접모집150' not in html(guest,'/direct')
    assert guest.get(path+'/qr.svg').status_code == 404


def test_direct_return(service):
    c, uid = member(service,'login150@example.test','reviewer')
    for target in ('/campaign/32',direct150.RESUME,'//evil.example','/campaign/2?bad=1'):
        guest = service.app.test_client()
        guest.get('/login')
        response = post(guest,'/login',email='login150@example.test',password='testpass123',next=target)
        assert response.location == (target if target in ('/campaign/32',direct150.RESUME) else '/')


def test_signup_preserves_draft_destination(service):
    guest = service.app.test_client()
    guest.get('/register')
    response = post(guest,'/register',role='advertiser',name='테스트',business='테스트업체',
                    industry='뷰티',email='signup150@example.test',password='testpass123',
                    next=direct150.RESUME)
    assert response.status_code == 302
    assert response.location == direct150.auth_url('/login', direct150.RESUME)
    assert 'value="/campaign/new?resume=1"' in html(guest,response.location)
