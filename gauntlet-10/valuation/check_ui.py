from playwright.sync_api import sync_playwright
from pathlib import Path
import os
with sync_playwright()as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox','--disable-dev-shm-usage'])
 p=b.new_page(viewport=dict(width=390,height=844));errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(Path(__file__).with_name('Neural-Investing-10.html').resolve().as_uri())
 assert not errors,errors
 p.screenshot(path='/tmp/g10mobile.png')
 for width in [320,390,1080]:
  p.set_viewport_size(dict(width=width,height=844))
  print(width,p.evaluate("""async ()=>{let n=0;document.querySelectorAll('details').forEach(e=>e.open=true);
   for(let id of Object.keys(D)){
    $('sample').value=id;draw()
    for(let i=0;i<5;i++){
     $('controls').children[i].click()
     for(let j=0;j<11;j++){
       $('bars').children[j].click();n++;
       if(n%4==0)await new Promise(r=>setTimeout(r,5));
       if(!$('detail').textContent.includes(String(year)))throw Error('wrong year')
     }
    }
    if(/NaN|undefined/.test(document.body.innerText)||document.body.scrollWidth>innerWidth)throw Error('layout '+id+' '+document.body.scrollWidth)
   }return n}"""))
 print(p.evaluate("""async ()=>{let n=0;for(let i=2015;i<=2025;i++){year=i;draw();for(let opt of $('ticker').options){$('ticker').value=opt.value;issuer();if(!$('caseTitle').textContent.startsWith(opt.value+' · '+year))throw Error('invalid issuer');if(++n%20==0)await new Promise(r=>setTimeout(r,3))}}return n}"""))
 assert not errors,errors
 b.close()
