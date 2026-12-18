"""Structured details for direct campaigns. Legacy listings remain valid."""
from datetime import date
from urllib.parse import urlsplit
import json
import re
from flask import request
import v05_store as s

KINDS = ('방문형','배송형','기자단','온라인형','재택형','구매평','공동체험형','장기체험형','서포터즈','콘텐츠 제작형','기타')
CHANNELS = ('블로그','인스타그램','유튜브','틱톡','릴스','쇼츠','네이버 클립','스레드')
SCHEDULE = [('announce','선정 발표'),('experience','체험 시작'),('finish','체험 종료'),('due','리뷰 마감')]


def migrate(c):
    c.execute("""CREATE TABLE IF NOT EXISTS v170_details(
        cid BIGINT PRIMARY KEY, kind TEXT NOT NULL, channels TEXT NOT NULL,
        payload TEXT NOT NULL, revision INTEGER NOT NULL)""")


    c.execute("""CREATE TABLE IF NOT EXISTS v173_terms(
        cid BIGINT, reviewer BIGINT, revision INTEGER, recorded TEXT, payload TEXT,
        PRIMARY KEY(cid,reviewer,revision))""")


def record(c,cid,reviewer=0):
    row=s.one(c,"""SELECT a.title,a.category,a.channel,a.region,a.minimum,a.reward,a.capacity,
        m.opens,m.closes,m.benefit,m.conditions,m.description FROM campaigns a
        LEFT JOIN v05_campaigns m ON m.cid=a.id WHERE a.id=?""",(cid,))
    data=dict(row)
    data.update(get(c,cid))
    c.execute("""INSERT INTO v173_terms VALUES(?,?,?,?,?) ON CONFLICT(cid,reviewer,revision) DO NOTHING""",
        (cid,reviewer,data.get('revision',0),s.stamp(),json.dumps(data,ensure_ascii=False)))


def apply(c,uid,cid,message):
    s.lock_user(c,uid)
    before=s.one(c,"SELECT status FROM v05_applications WHERE cid=? AND reviewer=?",(cid,uid))
    s.apply(c,uid,cid,message)
    if before and before['status']!='cancelled':return
    record(c,cid,uid)


def get(c,cid):
    row=s.one(c,'SELECT payload,revision FROM v170_details WHERE cid=?',(cid,))
    return dict(json.loads(row['payload']),revision=row['revision']) if row else {}


def details(form,channel,closes):
    d={}
    for key,limit in [('kind',30),('keywords',300),('mission',2000),('venue',300),('expenses',300)]:
        d[key]=form.get(key,'').strip()
        if len(d[key])>limit:
            raise ValueError('입력 길이를 확인하세요.')
    if d['kind'] and d['kind'] not in KINDS:
        raise ValueError('체험 유형 오류')
    extra=form.getlist('extra')
    if any(ch not in CHANNELS for ch in extra):
        raise ValueError('추가 채널 오류')
    d['channels']=list(dict.fromkeys([channel]+extra))
    d['mode']='모두' if form.get('multi')=='all' else '택 1'
    d['images']=[]
    for i in range(4):
        src=form.get(f'photo{i}','').strip()
        if not src:
            continue
        if src.startswith("/photo/"):continue
        parsed=urlsplit(src)
        if (len(src)>1500 or parsed.scheme!='https' or parsed.netloc!=parsed.hostname
                or not re.fullmatch(r'(?:[a-z0-9-]+\.)+[a-z]{2,63}',parsed.hostname or '')
                or parsed.hostname.endswith(('.local','.internal','.localhost'))
                or re.search(r'[\s\\]',src)):
            raise ValueError('사진은 공개 HTTPS 이미지 주소만 등록하세요.')
        d['images'].append(src)
    for k in ['value','photos','videos','words']:
        raw=form.get(k,'').strip()
        if raw and (not re.fullmatch('[0-9]{1,10}',raw) or int(raw)>2147483647):
            raise ValueError('금액과 수량은 0 이상의 정수로 입력하세요.')
        d[k]=int(raw) if raw else None
    last=closes
    for key,label in SCHEDULE:
        raw=form.get(key,'')
        if raw:
            raw=date.fromisoformat(raw).isoformat()
            if raw<last:
                raise ValueError(label+' 날짜가 앞선 일정보다 빠릅니다.')
            last=raw
        d[key]=raw
    return d


def save(c,cid,values,meta):
    import lab18
    d=details(request.form,values[2],meta[1])
    lab18.photos(c,cid,d)
    c.execute("""INSERT INTO v170_details(cid,kind,channels,payload,revision) VALUES(?,?,?,?,1)
        ON CONFLICT(cid) DO UPDATE SET kind=excluded.kind,channels=excluded.channels,
        payload=excluded.payload,revision=v170_details.revision+1""",
        (cid,d['kind'],'|'.join(d['channels']),json.dumps(d,ensure_ascii=False)))
    record(c,cid)
    return cid


def create(c,uid,values,meta):
    return save(c,s.add_campaign(c,uid,values,meta),values,meta)


def cards(rows,today):
    items=[]
    for row in rows:
        item=dict(row)
        item['details']=json.loads(item.pop('payload') or '{}')
        item['days']=(date.fromisoformat(item['closes'])-date.fromisoformat(today)).days if item['closes'] else None
        items.append(item)
    return items
