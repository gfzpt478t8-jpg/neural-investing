from playwright.sync_api import sync_playwright
from pathlib import Path
import os,shutil
with sync_playwright()as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN') or shutil.which('chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
 p=b.new_page(viewport=dict(width=390,height=844))
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(Path(__file__).with_name('Neural-Investing-12.html').resolve().as_uri())
 p.screenshot(path='/tmp/g12mobile.png')
 for width in [320,390,1080]:
  p.set_viewport_size(dict(width=width,height=844))
  print(width,p.evaluate("""()=>{let n=0;document.querySelectorAll('details').forEach(e=>e.open=true);
   for(let id of Object.keys(R)){
    $('sample').value=id
    for(let i=0;i<4;i++){
     $('controls').children[i].click()
     for(let v of [0,10,40]){
       $('fees').value=v;draw();n++
       if($('chart').children.length!==R[id][metric].n||$('gap').textContent.includes('NaN'))throw Error('chart')
       if(document.body.scrollWidth>innerWidth)throw Error('overflow')
     }
    }
   }
   for(let j=0;j<G.length;j++){
    $('pick').value=j;show();n++;
    if(!$('gcase').textContent.includes(G[j].date)||$('gcase').querySelectorAll('a').length!==2)throw Error('filing')
   }return n}"""))
  assert not errors,errors
 b.close()
