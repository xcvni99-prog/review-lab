"""Inspect actual home Jinja output at four viewport sizes."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_v143_design import home_body
from test_v142_design import shell
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    for member in (False,True):
        html=shell(home_body((12,3) if member else (0,0),member,[{'id':1,'title':'정보 공유'}] if member else [],[{'tone':'pink','title':'이벤트','body':'안내','link':'/guide'}]),member,'/')
        for width,height in [(1920,1080),(1440,900),(768,1024),(390,844)]:
            page=browser.new_page(viewport={'width':width,'height':height})
            page.set_content(html,wait_until='domcontentloaded')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(member,width,'overflow')
            cards=page.locator('.v143-feature');assert cards.count()==4
            boxes=[c.bounding_box() for c in cards.all()]; first=boxes[0]
            assert sum(abs(b['y']-first['y'])<1 for b in boxes)==(2 if width==390 else 4)
            assert all(abs(b['height']-first['height'])<1 and abs(b['width']-first['width'])<1 for b in boxes)
            assert page.locator('.v143-promo-header').bounding_box()['height']<180
            assert page.locator('.v143-promo-footer a').get_attribute('href')=='/community'
            assert page.locator('.v143-promo-stats').count()==int(member)
            assert page.locator('.v130-banner').bounding_box()['height']<200
            print(f'PASS home {"reviewer" if member else "guest"} {width}x{height}',flush=True)
            page.close()
    browser.close()
