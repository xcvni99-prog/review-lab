from xml.etree import ElementTree as ET
from urllib.parse import urlencode

from test_app import service
from test_v05_web import member, campaign_data, post, html
from growth153 import BASE


def setup_campaign(service):
    a, _ = member(service,'owner150@example.test','advertiser')
    response = post(a,'/campaign/new',**campaign_data(title='서울 & 뷰티 <모집>',capacity=2))
    return a,response.location.split('?')[0]


def test_report_access_and_measurement(service):
    a,path = setup_campaign(service)
    b,_ = member(service,'other153@example.test','advertiser')
    r,uid = member(service,'review153@example.test','reviewer')
    stats = path+'/stats'
    assert stats in html(a,'/campaign/manage')
    assert b.get(stats).status_code == 404
    assert r.get(stats).status_code == 403
    assert r.post(path+'/view',data={'source':'share'}).status_code == 403
    assert post(a,path+'/view',source='home').status_code == 204
    assert '집계된 조회가 없습니다' in html(a,stats)
    assert post(r,path+'/view',source='bad').status_code == 400
    for source in ['share','external']:
        assert post(r,path+'/view',source=source).status_code == 204
    assert post(r,path+'/apply',message='신청').status_code == 302
    report = html(a,stats)
    assert '공유 링크' in report and '통합검색' in report and '2회' in report
    assert report.count('50.0%') == 2
    assert post(r,path+'/cancel').status_code == 302
    assert '50.0%' not in html(a,stats)


def test_private_favorites(service):
    a,path = setup_campaign(service)
    r,_ = member(service,'review153@example.test','reviewer')
    b,_ = member(service,'other153@example.test','reviewer')
    assert post(a,path+'/save').status_code == 403
    assert post(r,path+'/save').status_code == 303
    assert '관심 해제' in html(r,path)
    assert path in html(r,'/direct/saved')
    assert path not in html(b,'/direct/saved')
    assert '관심 저장</span><strong>1명' in html(a,path+'/stats')
    assert post(r,path+'/save',remove='1').status_code == 303
    assert path not in html(r,'/direct/saved')


def test_public_search_metadata(service):
    a,path = setup_campaign(service)
    c = service.app.test_client()
    body = html(c,path+'?src=share')
    assert '<title>체험단 설계소 | 서울 &amp; 뷰티 &lt;모집&gt;</title>' in body
    assert 'property="og:title" content="서울 &amp; 뷰티 &lt;모집&gt; | 체험단 설계소"' in body
    assert 'rel="canonical" href="'+BASE+path+'"' in body
    assert 'og:image' in body and 'data-visit153' in body
    assert BASE+'/sitemap.xml' in html(c,'/robots.txt')
    listing = '/direct?'+urlencode({'region':'서울'})
    assert '서울 체험단 직접 모집' in html(c,listing)
    assert 'noindex' in html(c,'/direct?q=abc')
    def urls():
        root = ET.fromstring(c.get('/sitemap.xml').data)
        return {x.text for x in root.findall('.//{*}loc')}
    assert BASE+path in urls() and BASE+listing in urls()
    assert post(a,path+'/close').status_code == 302
    assert BASE+path not in urls() and BASE+listing not in urls()
    assert 'noindex' in html(c,path)
    assert 'data-visit153' not in html(c,path)
