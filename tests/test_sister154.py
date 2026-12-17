from test_app import service, login


def test_link154(service):
    client = service.app.test_client()
    link = 'href="https://keyword-lab.onrender.com/?src=review-lab" target="_blank" rel="noopener noreferrer"'
    for path in ('/', '/direct', '/external'):
        assert client.get(path).get_data(as_text=True).count(link) == 1
    login(client)
    assert link in client.get('/').get_data(as_text=True)
    assert link not in client.get('/admin/collection').get_data(as_text=True)
