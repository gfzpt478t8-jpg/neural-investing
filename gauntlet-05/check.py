from playwright.sync_api import sync_playwright
from pathlib import Path
import os
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(Path('Neural-Investing-05.html').resolve().as_uri())
 assert not errors,errors
 page.screenshot(path='/tmp/g05ui.png')
 page.evaluate("document.querySelectorAll('details').forEach(e=>e.open=true)")
 for size in (320,390,1080):
    page.set_viewport_size(dict(width=size,height=844))
    for group in ('primary','dow'):
        page.click('#'+group)
        for k in ['spread','adjust','active','avoid','avoidAdjust','quality','combo']:
            page.select_option('#metric',k)
            assert page.locator('.bar').count()==11
            assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),size
 assert page.evaluate('''p.every(a=>{let v=solve(a,a.params[1],a.params[5]);return v==null?a.implied==null:Math.abs(v-a.implied)<1e-8})''')
 page.select_option('#ticker','1')
 assert 'MU' in page.inner_text('#spot')
 start=page.inner_text('#margins')
 page.locator('#g').fill('15')
 assert page.inner_text('#margins')!=start
 page.click('#reset')
 assert page.inner_text('#margins')==start
 assert not errors,errors
 print('Browser checks passed')
 b.close()
