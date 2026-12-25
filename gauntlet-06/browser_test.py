from playwright.sync_api import sync_playwright
from pathlib import Path
import os
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844})
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(Path('Neural-Investing-06.html').resolve().as_uri())
 assert not errors,errors
 page.screenshot(path='/tmp/g06ui.png')
 page.evaluate("document.querySelectorAll('details').forEach(e=>e.open=true)")
 for size in (320,390,1080):
    page.set_viewport_size(dict(width=size,height=844))
    print(size,page.evaluate("""()=>{let total=0;for(let g of keys){
    $(g).click();$('case').value=g;reality();
    for(let o of $('metric').options){$('metric').value=o.value;draw(g)
    for(let b of document.querySelectorAll('#bars button')){b.click()
    let a=R[g].annual.find(v=>v.year===year)
    if(document.querySelectorAll('#picks tbody tr').length!==a.n)throw Error(g)
    if(!$('year').textContent.includes(pp(a[o.value])))throw Error('metric')
    total++}}
    }
    for(let o of $('sector').options){$('sector').value=o.value;industry();if($('repair').innerHTML.includes('NaN'))throw Error('range')}
    return [total,innerWidth,document.documentElement.scrollWidth,[...document.querySelectorAll('table')].filter(e=>e.getBoundingClientRect().right>innerWidth).map(v=>v.parentNode.id)]}"""))
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),size
 page.locator('#primary').click();page.select_option('#metric','score')
 page.locator('[data-y="2017"]').click()
 assert '2017' in page.inner_text('#year')
 assert not errors,errors
 print('Browser checks passed')
 b.close()
