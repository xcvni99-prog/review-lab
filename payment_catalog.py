"""Approved Groble checkout identifiers; prices derived from approved policy."""
import v05_policy as p
SUB={('reviewer','PRO'):'CkgkEY',('reviewer','PREMIUM'):'LAr6JS',('advertiser','PRO'):'BEyLKG',('advertiser','PREMIUM'):'kWBMFx'}
ADS={}
for role,days,rows in [('reviewer',(5,7,14,30),('ztWead MRJ5ub R56izG yTXGZ7','tid2Uh U8snxn FvK5YD gBQvTv','f42Hge pxHT39 daFhsY x79VcK')),('advertiser',(7,14,30),('ejzkiv YHDqAz Sgjpy5','vsVgHN R56GzG aUvVpJ','kWBfFx hrN7ft uzkEdR'))]:
    for plan,codes in zip(p.PLANS,rows):
        for day,code in zip(days,codes.split()):ADS[role,plan,day]=code
PRODUCTS={code:(role,plan,0,p.PRICES[role][p.tier(plan)]) for (role,plan),code in SUB.items()}
PRODUCTS.update({code:(role,plan,day,p.ad_price(role,day,plan)) for (role,plan,day),code in ADS.items()})
def link(code,ref):
    from urllib.parse import urlencode
    return 'https://www.groble.im/payment/'+code+'?'+urlencode({'ref':ref})
