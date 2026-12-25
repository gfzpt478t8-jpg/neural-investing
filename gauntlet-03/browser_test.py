from playwright.sync_api import sync_playwright
from pathlib import Path
import os
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(Path('Neural-Investing-03.html').resolve().as_uri())
 assert not errors,errors
 page.screenshot(path='/tmp/g03ui.png')
 print(page.inner_text('#req'))
 print(page.evaluate("""()=>{let n=0,tested=0;for(let s of ['primary','dow']){
 show(s);for(let z of d.annual){$('year').value=z.year;changeYear();
 for(let r of cohort){$('company').value=r.key;choose();n++;
 if(r.root==='exact'){let [v,k]=solve(r,r.target,.10);if(Math.abs(v-r.implied)>1e-8||k)throw Error(r.key);tested++}
 if($('identity').innerText.includes('undefined'))throw Error(r.key)
 }}}return {tested,n}}"""))
 page.click('#primary')
 page.click('#outcome summary')
 assert '17.1%'in page.inner_text('#after')
 page.fill('#rate','12')
 assert page.inner_text('#req')!='6.55%'
 page.click('#reset')
 assert page.inner_text('#req')=='6.55%'
 page.click('#dow')
 print(page.inner_text('#req'))
 page.fill('#margin','3.5')
 print(page.inner_text('#req'))
 page.select_option('#year','2016')
 page.locator('#cohort').evaluate('el=>el.parentElement.open=true')
 page.click('[data-key="2015-DD-old"]')
 assert page.input_value('#company')=='2015-DD-old'
 page.evaluate("document.querySelectorAll('details').forEach(e=>e.open=true)")
 for w in [320,390,1280]:
    page.set_viewport_size(dict(width=w,height=810))
    assert page.evaluate('document.documentElement.scrollWidth')<=w,w
 assert not errors,errors
 print('ok')
