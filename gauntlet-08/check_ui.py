from playwright.sync_api import sync_playwright
from pathlib import Path
import os
with sync_playwright()as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),args=['--no-sandbox'])
 page=b.new_page(viewport={'width':390,'height':844});errors=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.goto(Path('Neural-Investing-08.html').resolve().as_uri())
 assert not errors,errors
 page.screenshot(path='/tmp/g8mobile.png')
 for width in [320,390,1080]:
  page.set_viewport_size(dict(width=width,height=844))
  print(width,page.evaluate("""()=>{let n=0;document.querySelectorAll('details').forEach(e=>e.open=true);
   for(let name of Object.keys(labels)){
    $('sample').value=name;draw()
    for(let i=0;i<4;i++){
     $('options').children[i].click();
     for(let j=0;j<11;j++){
       $('bars').children[j].click();
       if(!$('detail').textContent.includes(String(2015+j)))throw Error('year');
       n++;
     }
    }
    if(/NaN|undefined/.test(document.body.innerText)||document.body.scrollWidth>innerWidth)throw Error('layout '+name+' '+document.body.scrollWidth)
   }return n}"""))
 assert not errors,errors
 b.close()
