import os, sqlite3, secrets
from flask import Flask, request, session, redirect, render_template_string, abort
from werkzeug.security import generate_password_hash, check_password_hash
app=Flask(__name__); app.secret_key=os.environ.get('SECRET_KEY') or secrets.token_hex(32)
DB=os.environ.get('DB_PATH','review.db')
def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c
with db() as c:
 c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,role TEXT,plan TEXT DEFAULT 'FREE',name TEXT,category TEXT DEFAULT '',channel TEXT DEFAULT '',region TEXT DEFAULT '',visitors INTEGER DEFAULT 0,public INTEGER DEFAULT 0); CREATE TABLE IF NOT EXISTS campaigns(id INTEGER PRIMARY KEY,owner INTEGER,title TEXT,category TEXT,channel TEXT,region TEXT,minimum INTEGER,reward INTEGER,capacity INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS proposals(id INTEGER PRIMARY KEY,sender INTEGER,receiver INTEGER,campaign INTEGER,message TEXT,status TEXT DEFAULT '대기',created TEXT DEFAULT CURRENT_TIMESTAMP);''')
PAGE='''<!doctype html><html lang="ko"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>체험단 설계소</title><style>body{font:16px system-ui,sans-serif;background:#f5f7fa;color:#243449;margin:0}header,main{max-width:1050px;margin:auto;padding:24px}header{display:flex;justify-content:space-between;align-items:center}a{color:#17665e;text-decoration:none}section{background:white;border:1px solid #dce4e9;border-radius:14px;padding:24px;margin:16px 0}input,select,button,textarea{font:inherit;padding:10px;border:1px solid #cbd5df;border-radius:7px;margin:5px;max-width:90%}button{background:#17665e;color:white;cursor:pointer}label{display:block}small{color:#637487}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}.grid section{margin:0}h1{font-size:30px}</style><header><a href="/"><b>체험단 설계소</b></a><nav><a href="/plans">요금제</a>　{% if u %}<a href="/logout">로그아웃</a>{% else %}<a href="/login">로그인</a>{% endif %}</nav></header><main>{{ body|safe }}</main></html>'''
def user():
 with db() as c:return c.execute('SELECT * FROM users WHERE id=?',(session.get('uid'),)).fetchone()
def page(body,**kw):return render_template_string(PAGE,u=user(),body=render_template_string(body,**kw))
def require(role=None):
 u=user()
 if not u or (role and u['role']!=role):abort(403)
 return u
@app.before_request
def csrf():
 if 'csrf' not in session:session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and request.form.get('csrf')!=session['csrf']:abort(403)
@app.context_processor
def ctx():return dict(token=session.get('csrf'))
F='<input type="hidden" name="csrf" value="{{ token }}">'
@app.route('/register',methods=['GET','POST'])
def register():
 if request.method=='POST':
  f=request.form
  if f['role'] not in ('reviewer','advertiser') or len(f['password'])<8:abort(400)
  try:
   with db() as c:c.execute('INSERT INTO users(email,password,role,name) VALUES(?,?,?,?)',(f['email'].strip().lower(),generate_password_hash(f['password']),f['role'],f['name']))
  except sqlite3.IntegrityError:return page('이미 등록된 이메일입니다.'),409
  return redirect('/login')
 return page('<section><h1>회원가입</h1><form method="post">'+F+'<label>이름<input name="name" required></label><label>이메일<input type="email" name="email" required></label><label>비밀번호<input type="password" name="password" minlength="8" required></label><select name="role"><option value="reviewer">리뷰어</option><option value="advertiser">광고주</option></select><button>가입</button></form></section>')
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  with db() as c:u=c.execute('SELECT * FROM users WHERE email=?',(request.form['email'].strip().lower(),)).fetchone()
  if not u or not check_password_hash(u['password'],request.form['password']):return page('로그인 정보가 올바르지 않습니다.'),401
  session.clear();session['uid']=u['id'];return redirect('/')
 return page('<section><h1>로그인</h1><form method="post">'+F+'<input name="email" type="email" required><input name="password" type="password" required><button>로그인</button></form><a href="/register">회원가입</a></section>')
@app.route('/logout')
def logout():session.clear();return redirect('/')
@app.route('/plans')
def plans():return page('<h1>요금제</h1>{% for role,prices in [("리뷰어",[0,9900,13900]),("광고주",[0,19900,39900])] %}<h2>{{role}}</h2><div class="grid">{% for p in prices %}<section><b>{{["FREE","PRO","PREMIUM"][loop.index0]}}</b><h2>{{"{:,}".format(p)}}원 / 월</h2><p>{{ (["체험단 검색","광고주 추천 및 제안 수신","직접 협업 제안 및 우선 노출"] if role=="리뷰어" else ["기본 모집","정밀 추천 및 캠페인 관리","통합 마케팅 운영"])[loop.index0] }}</p></section>{% endfor %}</div>{% endfor %}<p>개발 버전: 결제 미연동</p>')
@app.route('/')
def home():
 u=user()
 with db() as c: rows=c.execute('SELECT * FROM campaigns ORDER BY id DESC').fetchall(); proposals=c.execute('SELECT p.*,u.name FROM proposals p JOIN users u ON u.id=p.sender WHERE receiver=?',(u['id'] if u else 0,)).fetchall()
 return page('<h1>체험단과 협찬의 시작</h1>{% if u %}<section><h2>{{u.name}}님 · {{u.plan}}</h2><a href="/profile">프로필 관리</a> {% if u.role=="advertiser" %}　<a href="/campaign/new">공고 등록</a>{% endif %}</section><section><h2>받은 협찬 제안</h2>{% for p in proposals %}<p>{{p.name}}: {{p.message}} · {{p.status}}</p>{% else %}받은 제안이 없습니다.{% endfor %}</section>{% else %}<section><a href="/register">무료 회원가입</a></section>{% endif %}<h2>자체 체험단 공고</h2>{% for r in rows %}<section><h3>{{r.title}}</h3>{{r.category}} · {{r.channel}} · {{r.region}} · 원고료 {{r.reward}}원 {% if u and u.id==r.owner %}<p><a href="/match/{{r.id}}">리뷰어 추천</a></p>{% endif %}</section>{% else %}<section>등록된 공고가 없습니다.</section>{% endfor %}',u=u,rows=rows,proposals=proposals)
@app.route('/profile',methods=['GET','POST'])
def profile():
 u=require()
 if request.method=='POST':
  f=request.form
  with db() as c:c.execute('UPDATE users SET category=?,channel=?,region=?,visitors=?,public=? WHERE id=?',(f['category'],f['channel'],f['region'],max(0,int(f['visitors'])),int('public' in f),u['id']))
  return redirect('/')
 return page('<section><h1>프로필 관리</h1><form method="post">'+F+'{% for k,n in [("category","활동 분야"),("channel","채널"),("region","지역"),("visitors","일 방문자 (자기 신고)")] %}<label>{{n}}<input name="{{k}}" value="{{u[k]}}" required></label>{% endfor %}<label><input type="checkbox" name="public" {% if u.public %}checked{% endif %}>광고주 추천 공개 동의</label><button>저장</button></form></section>',u=u)
@app.route('/campaign/new',methods=['GET','POST'])
def campaign():
 u=require('advertiser'); limits={'FREE':(3,10),'PRO':(20,50),'PREMIUM':(100,200)}; limit,cap=limits[u['plan']]
 if request.method=='POST':
  f=request.form; n=int(f['capacity'])
  with db() as c:
   count=c.execute("SELECT count(*) FROM campaigns WHERE owner=? AND strftime('%Y-%m',created)=strftime('%Y-%m','now')",(u['id'],)).fetchone()[0]
   if count>=limit or not 1<=n<=cap:abort(400)
   c.execute('INSERT INTO campaigns(owner,title,category,channel,region,minimum,reward,capacity) VALUES(?,?,?,?,?,?,?,?)',(u['id'],f['title'],f['category'],f['channel'],f['region'],max(0,int(f['minimum'])),max(0,int(f['reward'])),n))
  return redirect('/')
 return page('<section><h1>공고 등록</h1><form method="post">'+F+'{% for k,n in [("title","제목"),("category","분야"),("channel","채널"),("region","지역"),("minimum","최소 방문자"),("reward","원고료"),("capacity","모집 인원")] %}<label>{{n}}<input name="{{k}}" required></label>{% endfor %}<button>등록</button></form></section>')
@app.route('/match/<int:cid>',methods=['GET','POST'])
def match(cid):
 u=require('advertiser')
 with db() as c:
  r=c.execute('SELECT * FROM campaigns WHERE id=? AND owner=?',(cid,u['id'])).fetchone()
  if not r:abort(404)
  rows=c.execute("SELECT * FROM users WHERE role='reviewer' AND plan IN ('PRO','PREMIUM') AND public=1 AND category=? AND channel=? AND region=? AND visitors>=? ORDER BY CASE plan WHEN 'PREMIUM' THEN 0 ELSE 1 END, visitors DESC",(r['category'],r['channel'],r['region'],r['minimum'])).fetchall()
  if request.method=='POST':
   receiver=int(request.form['receiver']);limit={'FREE':5,'PRO':100,'PREMIUM':500}[u['plan']]
   count=c.execute("SELECT count(*) FROM proposals WHERE sender=? AND strftime('%Y-%m',created)=strftime('%Y-%m','now')",(u['id'],)).fetchone()[0]
   if receiver not in [x['id'] for x in rows] or count>=limit:abort(400)
   c.execute('INSERT INTO proposals(sender,receiver,campaign,message) VALUES(?,?,?,?)',(u['id'],receiver,cid,request.form['message'][:2000]));return redirect('/match/'+str(cid))
 return page('<h1>추천 리뷰어</h1><p>{{r.title}} · 조건 일치 및 공개 동의 회원</p>{% for x in rows %}<section><b>{{x.name}} · {{x.plan}}</b><p>일 방문자 {{x.visitors}}명 (자기 신고)</p><form method="post">'+F+'<input type="hidden" name="receiver" value="{{x.id}}"><textarea name="message" required></textarea><button>협찬 제안</button></form></section>{% else %}<section>조건에 맞는 리뷰어가 없습니다.</section>{% endfor %}',r=r,rows=rows,cid=cid)
if __name__=='__main__':app.run(host='0.0.0.0',port=int(os.environ.get('PORT',5000)))
