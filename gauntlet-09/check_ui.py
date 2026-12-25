import os
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright()as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox','--disable-dev-shm-usage'])
 p=b.new_page(viewport=dict(width=390,height=844));errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(Path('Neural-Investing-09.html').resolve().as_uri())
 assert not errors,errors
 p.screenshot(path='/tmp/g9mobile.png')
 for width in [320,390,1080]:
  p.set_viewport_size(dict(width=width,height=844))
  print(width,p.evaluate("""async ()=>{let n=0;document.querySelectorAll('details').forEach(e=>e.open=true);
   for(let id of Object.keys(names)){
     $('sample').value=id;draw()
     for(let i=0;i<3;i++){
      $('tabs').children[i].click()
      for(let j=0;j<$('bars').children.length;j++){
       $('bars').children[j].click();n++;if(n%5===0)await new Promise(r=>setTimeout(r,5));
       if(!$('detail').textContent.includes(String(year)))throw Error('wrong year')
      }
     }
     if(/NaN|undefined/.test(document.body.innerText)||document.body.scrollWidth>innerWidth)throw Error('bad layout '+id+' '+document.body.scrollWidth)
   }
   for(let g of ['main','combined','fresh']){$('group').value=g;errors()}
   return n}"""))
 print(p.evaluate("""async ()=>{let n=0;for(const r of R){if(++n%20===0)await new Promise(r=>setTimeout(r,4));year=r[0]+1;$('company').innerHTML='<option>'+r[1]+'</option>';issuer();if(!$('issuer').innerText.includes(r[3]))throw Error('invalid identifier')}return R.length}"""))
 assert not errors,errors
 b.close()
