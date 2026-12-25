from pathlib import Path
from lxml import html
import json,subprocess,time
for r in json.load(open('forward/pool.json')):
 t=r['ticker']
 dest=Path('live/'+t+'.json')
 url=f'https://stockanalysis.com/stocks/{t.lower()}/history/'
 f=Path('/tmp/'+t+'05.html')
 if not f.exists():
    time.sleep(.45)
    subprocess.run(['curl','-fsSL','--max-time','10',url,'-o',str(f)])
 if not f.exists():continue
 doc=html.parse(str(f));q=[[td.text_content()for td in row.xpath('./td')]for row in doc.xpath('//tr')]
 for a in q:
    if a and a[0]=='Dec 18, 2026':
        v=float(a[4].replace(',',''))
        if dest.exists():
            d=json.load(dest.open());print(t,v,d['spot'],flush=True)
            d['check']=[url,v]
        else:
            d=dict(source=url,ticker=t,spot=v,date='2026-12-18')
        dest.write_text(json.dumps(d));break
