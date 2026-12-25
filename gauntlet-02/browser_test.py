"""Optional interface check. Requires Playwright and a Chromium executable."""
from playwright.sync_api import sync_playwright
from pathlib import Path
import os,json
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(Path('Neural-Investing-02.html').resolve().as_uri())
 assert not errors,errors
 page.screenshot(path='/tmp/g02ui.png')
 print(page.inner_text('#need'),page.inner_text('#margin'))
 assert page.locator('#universe tr').count()==31
 assert page.locator('#universe button').count()==21
 assert page.evaluate('Array.from(document.links).every(x=>x.href.startsWith("https://"))')
 print(page.evaluate("""()=>{let n=0,err=0;
 for(let s in panel){reset(s);let x=panel[s];
 for(let k of [8,10,12]){let w=k/100;let y=valuations[s].roots[k];
 let a=solve(g=>value(x,g,x.margin,w)-x.ev,-.2,1),b=solve(m=>value(x,x.g,m,w)-x.ev,0,.8);
 for(let [t,l] of [[a,y.g],[b,y.m]]){if(t.length!==l.length)throw Error(s);for(let i=0;i<t.length;i++){n++;err=Math.max(err,Math.abs(t[i]-l[i]))}}}}
 if(err>1e-8||n!==96)throw Error('numerical mismatch');return {n,err}}"""))
 page.select_option('#ticker','META')
 page.fill('#w','12')
 assert page.inner_text('#need')=='31.04%'
 page.click('#reset')
 assert page.inner_text('#need')=='24.22%'
 page.fill('#recovery','100')
 assert '-3.50%' in page.inner_text('#stress')
 page.select_option('#fee','50')
 page.click('[data-t="OPEN"]')
 assert page.inner_text('#need')=='No solution'
 for w in [320,390,1280]:
    page.set_viewport_size(dict(width=w,height=810))
    assert page.evaluate('document.documentElement.scrollWidth')<=w,w
 assert not errors,errors
 b.close()
