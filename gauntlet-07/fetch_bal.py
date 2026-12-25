from pathlib import Path
import json,re,subprocess,time,concurrent.futures
from lxml import html
def get(url):
    time.sleep(.45)
    return subprocess.run(['curl','-fsSL','--max-time','20',url],capture_output=True).stdout
def retrieve(task):
    cik,ls=task
    d=json.loads(get('https://data.sec.gov/submissions/CIK'+cik.zfill(10)+'.json'))['filings']
    def parse(a):return dict(zip(a['accessionNumber'],a['primaryDocument']))
    lookup=parse(d['recent'])
    for f in d['files']:
        if any(acc not in lookup for k,acc in ls):
            try:lookup.update(parse(json.loads(get('https://data.sec.gov/submissions/'+f['name']))))
            except:pass
    for k,acc in ls:
        if acc not in lookup:print('notfound',k);continue
        url='https://www.sec.gov/Archives/edgar/data/'+cik+'/'+acc.replace('-','')+'/'+lookup[acc]
        try:
            root=html.fromstring(get(url))
            for el in root.xpath('//table'):
                s=' '.join(el.text_content().split())
                if 'total assets' in s.lower() and 'cash'in s.lower() and len(s)>400:
                    Path('marks/'+k+'.json').write_text(json.dumps(dict(url=url,accn=acc,table=s[:4900])))
                    print(k,len(s),flush=True);break
        except:print('download failure',k)
out={}
for k,x in json.load(open('ttm.json')).items():
    if x['sales'] and x['ebit']!=None and (x['cash']==None or x['debt']==None or x['ticker']=='IDXX'):
        out.setdefault(x['cik'],[]).append((k,x['provenance']['sales'][-1]['accn']))
with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(retrieve,out.items()))
