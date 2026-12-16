"""Browser checks of actual rendered Jinja templates, without a running Flask server."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'tests')]
from test_v142_design import shell,community_body
from test_v141_design import render
from test_v101_templates import plans
from playwright.sync_api import sync_playwright

def run():
    pages={'community-guest':shell(community_body()),'community-member':shell(community_body(True),True),'advertiser':render(),'plans':shell(plans(None),path='/plans')}
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
        for name,html in pages.items():
            for width,height in [(1440,900),(768,1024),(390,844)]:
                page=browser.new_page(viewport={'width':width,'height':height})
                page.set_content(html,wait_until='domcontentloaded')
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1'),(name,width,'overflow')
                if name.startswith('community'):
                    cards=page.locator('.v142-board');assert cards.count()==8
                    assert page.locator('.v142-board-icon svg').count()==8
                    positions=cards.evaluate_all('(els)=>els.map(e=>{const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})')
                    first=positions[0]; columns=sum(abs(x[1]-first[1])<1 for x in positions)
                    assert columns==(2 if width==390 else 4),(name,width,columns)
                    assert all(abs(x[2]-first[2])<1 and abs(x[3]-first[3])<1 for x in positions),(name,width,positions)
                    assert cards.first.evaluate('(e)=>getComputedStyle(e).textAlign')=='center'
                if name=='advertiser':
                    for selector in ['.v141-management .btn','.v141-filter select','.v141-filter button']:
                        for node in page.locator(selector).all():assert abs(node.bounding_box()['height']-44)<1,(width,selector,node.bounding_box())
                assert page.locator('.v10-footer').evaluate('(e)=>getComputedStyle(e).justifyContent')=='center'
                print(f'PASS {name} {width}x{height}')
                page.close()
        browser.close()
if __name__=='__main__':run()
