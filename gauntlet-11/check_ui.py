from playwright.sync_api import sync_playwright
from pathlib import Path
import os,shutil
with sync_playwright()as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN') or shutil.which('chromium'),args=['--no-sandbox','--disable-dev-shm-usage'])
 p=b.new_page(viewport=dict(width=390,height=844))
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(Path(__file__).with_name('Neural-Investing-11.html').resolve().as_uri())
 p.screenshot(path='/tmp/g11mobile.png')
 for width in [320,390,1080]:
  p.set_viewport_size(dict(width=width,height=844))
  print(width,p.evaluate("""()=>{let n=0;document.querySelectorAll('details').forEach(e=>e.open=true);
   for(let id of Object.keys(D.rows)){
    $('sample').value=id;draw(true)
    for(let i=0;i<3;i++){
     $('controls').children[i].click()
     for(let j=0;j<$('bars').children.length;j++){
       $('bars').children[j].click()
       if(!$('detail').textContent.includes(String(year)))throw Error('wrong year')
       for(let row of $('company').options){
        $('company').value=row.value;$('company').onchange();n++
        if(!$('pair').textContent.includes(row.text.split(' ')[0]))throw Error('wrong company')
       }
     }
     if(document.body.scrollWidth>innerWidth)throw Error('overflow')
    }
   }return n}"""))
  assert not errors,errors
 b.close()
