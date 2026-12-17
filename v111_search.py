"""Validated external search parameters and member-owned saved searches."""
import json
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode
from v05_store import lock_user

LIMIT = 20
TEXT = {'q':100,'source':50,'region':50,'district':50,'channel':50,'kind':50,'include':100,'exclude':100}
CHOICES = {'mode':('all','fee','ratio','closing'),'tab':('all','new','closing','under','paid','saved'),'status':('active','expired','all'),'view':('cards','list')}
NUMBERS = {'fee_min':2147483647,'fee_max':2147483647,'capacity_min':2147483647,'applicants_max':2147483647,'deadline_days':365}
FLAGS = ('paid_only','under_only','known_ratio')

def normalize(raw):
    from external_query import RETIRED_SOURCE
    if raw.get("source")==RETIRED_SOURCE:raise ValueError("지원이 종료된 플랫폼입니다. 검색 조건을 초기화해 주세요.")
    out={k:str(raw.get(k,'') or '').strip()[:n] for k,n in TEXT.items()}
    from v12_regions import REGIONS
    if out['district'] and out['district'] not in REGIONS.get(out['region'],[]):raise ValueError('세부 지역을 확인하세요.')
    for k,choices in CHOICES.items():
        v=raw.get(k,choices[0]);out[k]=v if v in choices else choices[0]
    if out['tab']!='saved':out['status']='active'
    for k,maximum in NUMBERS.items():
        v=str(raw.get(k,'') or '').strip()
        if v:
            if not v.isascii() or not v.isdigit() or len(v)>10 or int(v)>maximum:raise ValueError('숫자 검색 조건을 확인하세요.')
            v=str(int(v))
        out[k]=v
    v=str(raw.get('ratio_max','') or '').strip()
    if v:
        try:
            if len(v)>12:raise InvalidOperation
            n=Decimal(v)
            if not n.is_finite() or not 0<=n<=100000 or n.as_tuple().exponent < -3:raise InvalidOperation
            v=format(n,'f')
        except (InvalidOperation,ValueError):raise ValueError('경쟁률은 0~100000 사이의 숫자로 입력하세요.') from None
    out['ratio_max']=v
    for k in FLAGS:out[k]='1' if raw.get(k)=='1' else ''
    if out['fee_min'] and out['fee_max'] and int(out['fee_min'])>int(out['fee_max']):raise ValueError('최소 원고료가 최대 원고료보다 클 수 없습니다.')
    return out

def search_url(filters):
    return '/external?'+urlencode({k:v for k,v in filters.items() if v!=''})

def migrate(c):
    c.execute('CREATE TABLE IF NOT EXISTS v111_saved_searches(uid BIGINT NOT NULL,name TEXT NOT NULL,filters TEXT NOT NULL,PRIMARY KEY(uid,name))')

def saved(c,uid):
    return c.execute('SELECT name,filters FROM v111_saved_searches WHERE uid=? ORDER BY name',(uid,)).fetchall()

def save(c,uid,name,raw,replace=False):
    name=name.strip()
    if not name or len(name)>40:raise ValueError('검색 조건 이름은 1~40자로 입력하세요.')
    filters=normalize(raw);lock_user(c,uid)
    old=c.execute('SELECT name FROM v111_saved_searches WHERE uid=? AND name=?',(uid,name)).fetchone()
    if old and not replace:raise ValueError('같은 이름이 있습니다. 덮어쓰기를 선택하세요.')
    if not old and len(saved(c,uid))>=LIMIT:raise ValueError('검색 조건은 최대 20개까지 저장할 수 있습니다.')
    c.execute('INSERT INTO v111_saved_searches(uid,name,filters) VALUES(?,?,?) ON CONFLICT(uid,name) DO UPDATE SET filters=excluded.filters',(uid,name,json.dumps(filters,ensure_ascii=False)))
    return filters

def load(c,uid,name):
    row=c.execute('SELECT filters FROM v111_saved_searches WHERE uid=? AND name=?',(uid,name)).fetchone()
    return normalize(json.loads(row['filters'])) if row else None

def delete(c,uid,name):
    lock_user(c,uid)
    c.execute('DELETE FROM v111_saved_searches WHERE uid=? AND name=?',(uid,name))


def chips(filters):
    labels={'q':'검색어','source':'플랫폼','region':'지역','district':'시군구','channel':'채널','kind':'체험 형태',
            'include':'포함','exclude':'제외','fee_min':'최소 원고료','fee_max':'최대 원고료','capacity_min':'최소 모집',
            'applicants_max':'최대 신청','deadline_days':'마감까지','ratio_max':'최대 경쟁률',
            'paid_only':'원고료 있음','under_only':'모집 미달','known_ratio':'경쟁률 확인 가능'}
    result=[]
    for key,label in labels.items():
        value=filters[key]
        if not value:
            continue
        reduced=dict(filters)
        reduced.pop(key)
        reduced.pop('page',None)
        if key=='region':
            reduced.pop('district',None)
        if key not in FLAGS:
            suffix={'fee_min':'원','fee_max':'원','deadline_days':'일 이내','ratio_max':':1','capacity_min':'명','applicants_max':'명'}.get(key,'')
            label+=' '+(format(int(value),',') if key in NUMBERS else value)+suffix
        result.append((label,search_url(reduced)))
    for key,names in [('tab',{'new':'신규 24시간','closing':'마감 임박 3일','under':'모집 미달','paid':'원고료 공고','saved':'관심 공고'}),
                      ('status',{'expired':'모집 종료','all':'전체 상태'})]:
        if filters[key] in names:
            reduced={k:v for k,v in filters.items() if k not in (key,'page')}
            if key=='tab':
                reduced.pop('status',None)
            result.append((names[filters[key]],search_url(reduced)))
    return result
