import struct
from xml.etree import ElementTree
from test_app import service, login


def test_browser_titles(service):
    c = service.app.test_client()
    for path, label in [('/', '체험단 모집·리뷰어 매칭'),('/direct','직접 모집'),
                        ('/external','외부 체험단 통합검색'),('/reviewers','리뷰어 매칭'),
                        ('/advertiser','광고주 센터'),('/community','리뷰어 커뮤니티')]:
        response = c.get(path)
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert html.count('<title>') == 1
        assert f'<title>체험단 설계소 | {label}</title>' in html
        assert 'href="/static/favicon.svg"' in html
        assert 'href="/manifest.webmanifest"' in html
    login(c)
    assert '<title>체험단 설계소 | 관리자 센터</title>' in c.get('/admin/collection').get_data(as_text=True)


def test_icon_assets(service):
    c = service.app.test_client()
    response = c.get('/manifest.webmanifest')
    assert response.mimetype == 'application/manifest+json'
    manifest = response.get_json()
    assert manifest['name'] == '체험단 설계소'
    assert manifest['theme_color'] == '#EDE5FA'
    assert [i['sizes'] for i in manifest['icons']] == ['192x192','512x512']
    for n in [16,32,180,192,512]:
        path = '/static/apple-touch-icon.png' if n == 180 else f'/static/icon-{n}.png'
        if n >= 192:
            assert any(i['src'] == path for i in manifest['icons'])
        icon = c.get(path)
        assert icon.mimetype == 'image/png'
        assert struct.unpack('>II',icon.data[16:24]) == (n,n)
    ico = c.get('/favicon.ico').data
    assert c.get('/favicon.ico?v=155').data == ico
    assert struct.unpack('<HHH',ico[:6]) == (0,1,3)
    assert {ico[6+16*i] for i in range(3)} == {16,32,48}
    for i in range(3):
        size = ico[6+16*i]
        length,offset = struct.unpack_from('<II',ico,14+16*i)
        assert len(ico[offset:offset+length]) == length
        assert length == 40 + size*size*4 + ((size+31)//32)*4*size
    svg = c.get('/static/favicon.svg')
    assert svg.mimetype == 'image/svg+xml'
    assert ElementTree.fromstring(svg.data)[0].get('fill') == manifest['theme_color']
