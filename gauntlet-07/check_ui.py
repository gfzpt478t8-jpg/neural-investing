from playwright.sync_api import sync_playwright
from pathlib import Path
import os
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(Path('Neural-Investing-07.html').resolve().as_uri())
 assert not errors,errors
 page.screenshot(path='/tmp/g07.png')
 page.evaluate("document.querySelectorAll('details').forEach(e=>e.open=true)")
 for size in (320,390,1080):
    page.set_viewport_size(dict(width=size,height=844))
    print(size,page.evaluate("""()=>{let n=0;for(let g of Object.keys(L)){
    $('sample').value=g;draw();$('trapSample').value=g;
    for(let s of ['cheap','gap']){$('subset').value=s;traps()}
    for(let b of document.querySelectorAll('#bars button')){b.click()
    let a=G[g].annual.find(v=>v.year===year)
    if(document.querySelectorAll('.pick').length!==a.n)throw Error(g)
    if(!$('year').textContent.includes(pp(a.topDelta)))throw Error('metric')
    for(let el of document.querySelectorAll('.pick')){el.click();if(!$('caseCard').textContent.includes(el.textContent))throw Error('stock');n++}
    }}
    $('broad').value='neutral';broad()
    if(document.body.innerText.match(/NaN|undefined/))throw Error('null')
    return [n,innerWidth,document.documentElement.scrollWidth,[...document.querySelectorAll('table')].filter(e=>e.getBoundingClientRect().right>innerWidth).map(v=>v.parentNode.id)]}"""))
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),size
 page.select_option('#sample','berkshire')
 page.locator('[data-y="2020"]').click()
 assert '2020' in page.inner_text('#year')
 assert not errors,errors
 print('Browser checks passed')
 b.close()
