from playwright.sync_api import sync_playwright
from pathlib import Path
import os
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(Path('Neural-Investing-04.html').resolve().as_uri())
 assert not errors,errors
 page.screenshot(path='/tmp/g04ui.png')
 page.locator('#lab').scroll_into_view_if_needed()
 page.evaluate("document.getElementById('lab').scrollIntoView()")
 page.screenshot(path='/tmp/g04lab.png')
 print(page.inner_text('#prob'),page.inner_text('#need'))
 print(page.evaluate("""()=>{let n=0,tested=0;for(let s of ['primary','dow']){
 show(s);for(let z of d.annual){$('year').value=z.year;changeYear();
 for(let a of cohort){$('company').value=a.key;choose();n++;
 if(a.rank){
 if($('prob').innerText!==pc(a.p))throw Error(a.key);
 for(let i=0;i<3;i++){let b=hurdle(1,0,a.params[1]+(i-1)*.05);
 if((a.need[i]==null)!=(b==null)||Math.abs(b-a.need[i])>1e-8)throw Error(a.key);tested++}
 if(a.curves.some(v=>v.some((x,i)=>i&&x>v[i-1])))throw Error('monotonicity')}
 if($('identity').innerText.includes('undefined')||document.links.length<6||[...document.links].some(a=>!a.href.startsWith('https://')))throw Error(a.key)
 }}}return {tested,n}}"""))
 page.click('#primary')
 page.click('#outcome summary')
 assert '17.1%'in page.inner_text('#after')
 page.fill('#spot','200')
 assert page.inner_text('#prob')!='97.09%'
 page.select_option('#wacc','2')
 page.fill('#g','40')
 page.click('#reset')
 assert page.inner_text('#prob')=='97.09%'
 page.click('#dow')
 print(page.inner_text('#prob'),page.inner_text('#need'))
 page.select_option('#year','2016')
 page.locator('#cohort').evaluate('el=>el.parentElement.open=true')
 page.click('[data-key="2015-DD-old"]')
 assert page.input_value('#company')=='2015-DD-old'
 for s in ['primary','dow']:
    page.evaluate("show('"+s+"');document.querySelectorAll('details').forEach(e=>e.open=true)")
    for w in [320,390,1280]:
        page.set_viewport_size(dict(width=w,height=810))
        assert page.evaluate('document.documentElement.scrollWidth')<=w,w
 assert not errors,errors
 print('ok')
