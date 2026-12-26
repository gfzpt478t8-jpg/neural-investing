from playwright.sync_api import sync_playwright
from pathlib import Path
import os,shutil
with sync_playwright()as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN') or shutil.which('chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
 p=b.new_page(viewport=dict(width=390,height=844))
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(Path(__file__).with_name('Neural-Investing-13.html').resolve().as_uri())
 p.screenshot(path='/tmp/g13mobile.png')
 assert p.locator('#ann').inner_text()=='13.03%'
 for width in [320,390,1080]:
  p.set_viewport_size(dict(width=width,height=844))
  print(width,p.evaluate("""()=>{let n=0;document.querySelectorAll('details').forEach(e=>e.open=true);
   for(let b of $('periods').children){
    b.click()
    for(let opt of $('bench').options){
     $('bench').value=opt.value;
     for(let v of [0,10,25,50]){
       $('fees').value=v;draw();n++
       if($('curve').querySelectorAll('polyline').length!==2||$('ann').textContent.includes('NaN'))throw Error('chart')
       if(document.body.scrollWidth>innerWidth)throw Error('overflow')
       if(period==='main'&&v===10&&opt.value==='hold'&&$('other').textContent!=='14.65%')throw Error('SPY')
     }
    }
   }
   for(let j of Object.keys(Q)){
    $('quarter').value=j;show();n++;
    if(!$('ledger').textContent.includes(Q[j].enter)||$('holdings').children.length!==Q[j].k)throw Error('portfolio')
    if(document.body.scrollWidth>innerWidth)throw Error('portfolio overflow')
   }return n}"""))
  assert not errors,errors
 b.close()
