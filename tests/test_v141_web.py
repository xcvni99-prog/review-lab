from test_app import service,login

def test_advertiser_layout_live(service):
    guest=service.app.test_client();assert 'v141-filter-group' in guest.get('/advertiser').get_data(as_text=True)
    c=service.app.test_client();login(c,'admin@example.test','advertiser')
    r=c.get('/advertiser?category=뷰티');assert r.status_code==200
    html=r.get_data(as_text=True)
    assert 'class="v141-action-group"' in html and 'class="v141-filter-group"' in html
    assert '<option selected>뷰티</option>' in html
    assert 'class="admin-plan"' in html
    assert c.get('/community').status_code==200
