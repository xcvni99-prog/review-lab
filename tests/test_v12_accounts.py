import sqlite3
import pytest
import v12_accounts as a
from v12_regions import REGIONS
from v111_search import normalize
from external_query import build_query
from datetime import date

@pytest.fixture
def db():
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE users(id INTEGER PRIMARY KEY,name TEXT,password TEXT,category TEXT)')
    c.executemany('INSERT INTO users VALUES(?,?,?,?)',[(1,'A','old',''),(2,'B','old','')]);a.migrate(c);yield c;c.close()

def test_private_metadata(db):
    a.save(db,1,'advertiser','닉네임','010-1234-5678','업체','뷰티')
    assert a.metadata(db,1)['phone']=='01012345678'
    assert a.metadata(db,2)['phone']==''
    assert a.ad_category(db,{'id':1,'role':'advertiser'},'맛집')=='뷰티'
    with pytest.raises(ValueError):a.ad_category(db,{'id':2,'role':'advertiser'},'맛집')

@pytest.mark.parametrize('phone',['123','010-abc-1234','<script>'])
def test_invalid_phone(phone):
    with pytest.raises(ValueError):a.validate('reviewer','닉네임',phone)

def test_reset_single_use(db):
    token=a.issue(db,1,1000);assert token
    assert a.issue(db,1,1020) is None
    assert db.execute('SELECT digest FROM v12_reset').fetchone()[0]!=token
    assert not a.consume(db,'x'*32,'new',1050)
    assert a.consume(db,token,'new',1050)
    assert not a.consume(db,token,'other',1051)
    assert a.version(db,1)==1 and a.version(db,2)==0
    assert db.execute('SELECT password FROM users WHERE id=2').fetchone()[0]=='old'

def test_reset_expiry(db):
    token=a.issue(db,1,1000);assert not a.consume(db,token,'new',2800)

def test_regions_and_channels():
    assert len(REGIONS)==17
    f=normalize({'region':'서울','district':'강남구','channel':'블로그+클립'})
    sql,args,_=build_query(date(2026,12,16),'','','서울','블로그+클립','','all','all','active',None,f)
    assert '%블로그%' in args and '%클립%' in args and '%강남구%' in args
    with pytest.raises(ValueError):normalize({'region':'서울','district':'해운대구'})
