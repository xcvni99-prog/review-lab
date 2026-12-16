from test_app import service,login,token
from test_v05_web import post,html
import v12_accounts as accounts

def test_password_reset_flow(service,monkeypatch):
    c=service.app.test_client();login(c,'reset@example.test');other=service.app.test_client();other.get('/login');post(other,'/login',email='reset@example.test',password='testpass123');other.get('/')
    sent=[];monkeypatch.setattr(accounts,'send_reset',lambda email,t:sent.append((email,t)))
    c.get('/forgot-password');assert post(c,'/forgot-password',email='reset@example.test').status_code==200
    assert len(sent)==1
    c.get('/reset-password?token='+sent[0][1]);assert post(c,'/reset-password',reset_token=sent[0][1],password='changedpass123',password_confirm='changedpass123').status_code==302
    assert other.get('/account').status_code==403
    c.get('/login');assert post(c,'/login',email='reset@example.test',password='changedpass123').location=='/'

def test_account_and_advertiser_category(service):
    c=service.app.test_client();login(c,'advertiser12@example.test','advertiser')
    assert post(c,'/account',name='브랜드',phone='01012345678',business='업체',industry='뷰티').status_code==302
    body=html(c,'/ads?category=맛집');assert '등록 업종: 뷰티' in body and 'name="category"><option' not in body
    assert '01012345678' not in body
    assert '01012345678' in html(c,'/account')

def test_region_select(service):
    body=html(service.app.test_client(),'/external?region=서울&district=강남구&channel=블로그%2B클립')
    assert '강남구' in body and '블로그+클립' in body and 'name="district"' in body
