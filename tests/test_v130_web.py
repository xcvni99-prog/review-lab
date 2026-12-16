from test_app import service,login,token


def test_content_permissions_and_home(service):
    admin=service.app.test_client();login(admin)
    member=service.app.test_client();login(member,'member@example.test')
    assert member.get('/admin/content').status_code==403
    assert admin.get('/admin/content').status_code==200
    assert admin.post('/admin/content',data={'title':'bad'}).status_code==403
    for kind,title in [('notice','새 공지'),('banner','이벤트 배너')]:
        assert admin.post('/admin/content?kind='+kind,data=dict(csrf=token(admin),title=title,body='내용',tone='lavender',enabled='1',pinned='1',link='/plans')).status_code==302
    assert '새 공지' in member.get('/notices').get_data(as_text=True)
    assert '이벤트 배너' in member.get('/').get_data(as_text=True)
    assert '새 공지' in member.get('/notifications').get_data(as_text=True)
    assert member.post('/notifications',data=dict(csrf=token(member),key='all')).status_code==302
    assert service.app.test_client().get('/notifications').status_code==403


def test_creative_permission(service):
    c=service.app.test_client();login(c,'brand@example.test','advertiser')
    assert c.get('/ads/creative').status_code==200
    assert c.post('/ads/creative',data=dict(csrf=token(c),image='https://example.test/img.jpg',description='홍보 테스트')).status_code==302
    assert '홍보 테스트' in c.get('/ads/creative').get_data(as_text=True)
    assert service.app.test_client().get('/ads/creative').status_code==403
