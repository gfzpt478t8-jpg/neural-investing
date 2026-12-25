import os,subprocess,json,time
from pathlib import Path
from lxml import html
s=Path('/tmp/nvidia7')
def get(p,url):
 if not p.exists():
    time.sleep(.25)
    r=subprocess.run(['curl','-LsSf','--max-time','20',url,'-o',str(p)])
    if r.returncode:return b''
 return p.read_bytes()
u=json.loads(get(s,'https://data.sec.gov/submissions/CIK0001045810.json'))['filings'];a=[u['recent']]
for r in u['files']:
 if r['filingTo']>='2013':a.append(json.loads(get(Path('/tmp/nv7-'+r['name']),'https://data.sec.gov/submissions/'+r['name'])))
res={}
for k in a:
 for i,j in enumerate(k['form']):
    dt=k['filingDate'][i]
    if j!='10-K' or not '2013'<=dt<'2024':continue
    accession=k['accessionNumber'][i];url='https://www.sec.gov/Archives/edgar/data/1045810/'+accession.replace('-','')+'/'+k['primaryDocument'][i]
    x=get(Path('/tmp/nv7-'+dt),url)
    if not x:continue
    root=html.fromstring(x)
    for row in root.xpath('//tr'):
        text=' '.join(row.text_content().split())
        if len(text)<300 and ('purchases of property' in text.lower() or 'purchases related to property' in text.lower()):
            print(dt,text,flush=True)
            res[accession]=dict(filed=dt,url=url,line=text)
Path('nvda.json').write_text(json.dumps(res,indent=1))
