from datetime import timedelta
import pytest
import v111_search as s
import v111_ads as a
import v05_policy as p
import v05_store as store
from test_v05_policy_store import db,member
from test_v04_integration import db as external_db, row,store as seed,query

@pytest.mark.parametrize('bad',[{'fee_min':'-1'},{'fee_min':'100','fee_max':'10'},{'ratio_max':'NaN'},{'ratio_max':'1e999'},{'ratio_max':'1e-1000'},{'deadline_days':'366'},{'applicants_max':'x'}])
def test_invalid(bad):
    with pytest.raises(ValueError):s.normalize(bad)

def test_preset_owner_and_limit(db):
    member(db,1);member(db,2);s.migrate(db);s.migrate(db)
    expected=s.save(db,1,'서울',{'q':'서울','fee_min':'10000','ratio_max':'2.5','view':'list'})
    assert s.load(db,1,'서울')==expected and s.load(db,2,'서울') is None
    with pytest.raises(ValueError):s.save(db,1,'서울',{})
    s.save(db,1,'서울',{'q':'다른 검색'},True)
    s.delete(db,2,'서울');assert s.load(db,1,'서울')['q']=='다른 검색'
    for i in range(19):s.save(db,1,str(i),{})
    with pytest.raises(ValueError):s.save(db,1,'초과',{})
    s.delete(db,1,'서울');assert len(s.saved(db,1))==19
    assert len(s.saved(db,2))==0

def test_advanced_filters(external_db):
    seed(external_db,[row(1,title='서울 맛집',fee=10000,capacity=10,applicants=5),row(2,title='서울 뷰티',fee=20000,capacity=5,applicants=15),row(3,title='서울 미확인',fee=None,capacity=None,applicants=None),row(4,title='서울 맛집 제외',fee=30000,capacity=10,applicants=1),row(5,title='서울 맛집 마감',date='2026-12-30',fee=10000,capacity=10,applicants=5)])
    f=s.normalize(dict(fee_min='10000',fee_max='20000',ratio_max='1.5',capacity_min='5',applicants_max='10',deadline_days='7',include='서울 맛집',exclude='제외',paid_only='1',under_only='1',known_ratio='1'))
    assert [r['title'] for r in query(external_db,advanced=f)]==['서울 맛집']
    assert len(query(external_db,advanced=s.normalize({'fee_min':'0'})))==4
    assert len(query(external_db,advanced=s.normalize({'exclude':'%_'})))==5

@pytest.mark.parametrize('role,plan,days',[(r,t,d) for r in p.AD_PRICES for t in p.PLANS for d in p.AD_PRICES[r]])
def test_ad_preview_all_products(db,role,plan,days):
    member(db,1,role,plan);u=db.execute('SELECT * FROM users WHERE id=1').fetchone()
    info=a.preview(db,u,'뷰티',store.today(),days)
    assert info['price']==p.ad_price(role,days,plan) and info['available']==p.AD_SLOTS[role]
    assert info['saving']==p.AD_PRICES[role][days]-info['price'] and len(info['locations'])==(1 if role=='reviewer' else 3)
    assert db.execute('SELECT COUNT(*) FROM v05_ads').fetchone()[0]==0

def test_preview_reservations(db):
    member(db,1,'advertiser');member(db,2,'advertiser');u=db.execute('SELECT * FROM users WHERE id=2').fetchone()
    store.request_ad(db,1,'뷰티',7,store.today())
    assert a.preview(db,u,'뷰티',store.today(),7)['available']==2
    assert db.execute('SELECT COUNT(*) FROM v05_ads').fetchone()[0]==1
    with pytest.raises(ValueError):a.preview(db,u,'뷰티','2020-01-01',7)
    with pytest.raises(ValueError):a.preview(db,u,'뷰티',store.today(),5)

def test_external_template():
    from test_v101_templates import actual_template
    t=actual_template('app.py','external','상세 검색 조건')
    f=s.normalize({'view':'list','fee_min':'10000','paid_only':'1'})
    html=t.render(filters={**f,'page':1},advanced_active=True,rows=[],statuses=[],counts={},sources=['포블로그'],regions=['서울'],district_map={'서울':['강남구']},status='active',saved=set(),signed_in=True,q='',selected_source='',mode='all',region='',channel='',kind='',tab='all',total=0,page_no=1,prev_url=None,next_url=None,presets=[{'name':'<script>test</script>'}],token='test-token')
    assert 'extgrid v111-list' in html and 'name="fee_min"' in html and 'value="10000"' in html
    assert '&lt;script&gt;test&lt;/script&gt;' in html and '<script>test</script>' not in html
    assert 'test-token' in html and '현재 적용된 조건 저장' in html
