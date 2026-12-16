from test_app import service,login,token
from test_v05_web import html,post
from v121_members import OWNER_EMAIL

def test_operator_grant_and_badge(service,monkeypatch):
    monkeypatch.setenv('ADMIN_EMAILS',OWNER_EMAIL)
    c=service.app.test_client();login(c,OWNER_EMAIL,'advertiser')
    body=html(c,'/')
    assert '<span class="admin-mark">ADMIN</span>' in body
    assert 'ADMIN / PREMIUM' in body
    with service.db() as db:
        r=db.execute('SELECT id,plan FROM users WHERE email=?',(OWNER_EMAIL,)).fetchone()
        assert r['plan']=='PREMIUM';uid=r['id']
        assert db.execute('SELECT plan FROM rl_manual_plans WHERE uid=?',(uid,)).fetchone()['plan']=='PREMIUM'
    assert post(c,'/admin/members',uid=uid,plan='FREE').status_code==400

def test_admin_member_grants_and_search(service):
    a=service.app.test_client();login(a)
    b=service.app.test_client();login(b,'target@example.test')
    with service.db() as db:uid=db.execute('SELECT id FROM users WHERE email=?',('target@example.test',)).fetchone()['id']
    assert b.get('/admin/members').status_code==403
    assert post(b,'/admin/members',uid=uid,plan='PREMIUM').status_code==403
    assert a.post('/admin/members',data={'uid':uid,'plan':'PRO'}).status_code==403
    for plan in ('PRO','PREMIUM','FREE'):
        assert post(a,'/admin/members',uid=uid,plan=plan).status_code==302
        with service.db() as db:assert db.execute('SELECT plan FROM users WHERE id=?',(uid,)).fetchone()['plan']==plan
    assert 'target@example.test' in html(a,'/admin/members?q=target')
    assert post(a,'/admin/members',uid=2147483647,plan='PRO').status_code==404
