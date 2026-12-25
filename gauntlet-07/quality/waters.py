import os,subprocess,json,time
from pathlib import Path
from lxml import html
s=Path('/tmp/waters07')
def get(p,url):
 if not p.exists():
    time.sleep(.25)
    r=subprocess.run(['curl','-LsSf','--max-time','20',url,'-o',str(p)])
    if r.returncode:return b''
 return p.read_bytes()
u=json.loads(get(s,'https://data.sec.gov/submissions/CIK0001000697.json'))['filings'];a=[u['recent']]
for r in u['files']:
 if r['filingTo']>='2010':a.append(json.loads(get(Path('/tmp/wat7-'+r['name']),'https://data.sec.gov/submissions/'+r['name'])))
res={}
import concurrent.futures
def job(pair):
    k,i=pair
    j=k['form'][i]
    dt=k['filingDate'][i]
    if j!='10-K' or not '2010'<=dt<'2025':return
    accession=k['accessionNumber'][i];url='https://www.sec.gov/Archives/edgar/data/1000697/'+accession.replace('-','')+'/'+k['primaryDocument'][i]
    x=get(Path('/tmp/wat7-'+dt),url)
    if not x:return
    root=html.fromstring(x)
    for row in root.xpath('//tr'):
        text=' '.join(row.text_content().split())
        if len(text)<300 and ('property' in text.lower() and 'equipment' in text.lower()) and ('purchas' in text.lower() or 'additions' in text.lower() or 'investment' in text.lower()):
            print(dt,text,flush=True)
            res[accession]=dict(filed=dt,url=url,line=text)
with concurrent.futures.ThreadPoolExecutor(2) as pool:list(pool.map(job,[(k,i)for k in a for i,j in enumerate(k['form']) if j=='10-K']))
Path('waters.json').write_text(json.dumps(res,indent=1))
