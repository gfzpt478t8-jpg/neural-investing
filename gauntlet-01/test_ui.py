import os
from playwright.sync_api import sync_playwright
from pathlib import Path
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':390,'height':844})
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(Path('Neural-Investing-01.html').resolve().as_uri())
    assert not errors,errors
    print(page.locator('#median').inner_text())
    page.screenshot(path='/tmp/mobile.png')
    err=page.evaluate("""()=>{let max=0;for(let key in v.scenarios)for(let i=0;i<100;i++){let [r]=infer(i,key);r.forEach((v1,j)=>max=Math.max(max,Math.abs(v1/v.usd[key].E[i][j]-1)))}return max}""")
    print(err)
    assert err<1e-10
    page.select_option('#company',label='SOUN')
    assert 'Outside' in page.inner_text('#error')
    page.select_option('#scenario',value='stress')
    page.fill('#target','40')
    page.locator('#margin').press('ArrowRight')
    print(page.inner_text('#median'),page.inner_text('#pct'),page.inner_text('#implied'))
    assert page.inner_text('#pct')=='17%'
    for width in (320,390,1280):
        page.set_viewport_size(dict(width=width,height=820))
        assert page.evaluate('document.documentElement.scrollWidth')<=width
    assert not errors,errors
    browser.close()
