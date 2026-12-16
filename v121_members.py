"""Manual membership grants, separate from paid subscriptions and admin identity."""
import v05_policy as policy
import v05_store as store

OWNER_EMAIL = 'xcvni99@gmail.com'

def owner(u, admin_allowed):
    return bool(u and u['email'].strip().lower() == OWNER_EMAIL and admin_allowed(u))

def set_grant(c, uid, plan):
    policy.tier(plan)
    store.lock_user(c, uid)
    c.execute('INSERT INTO rl_manual_plans(uid,plan) VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET plan=excluded.plan', (uid,plan))
    active = store.one(c,'SELECT plan FROM v07_subscriptions WHERE uid=?',(uid,))
    effective = max((plan,active['plan'] if active else 'FREE'),key=policy.tier)
    c.execute('UPDATE users SET plan=? WHERE id=?',(effective,uid))
    return effective

def ensure_owner(c,u,admin_allowed):
    if not owner(u,admin_allowed):return
    grant=store.one(c,'SELECT plan FROM rl_manual_plans WHERE uid=?',(u['id'],))
    if u['plan']!='PREMIUM' or not grant or grant['plan']!='PREMIUM':
        set_grant(c,u['id'],'PREMIUM')
