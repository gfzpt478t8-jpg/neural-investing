from pathlib import Path
import json,subprocess,re,time
from lxml import html
def get(url,path):
 p=Path('/tmp/'+path)
 if not p.exists():
    time.sleep(.5)
    subprocess.run(['curl','-sSfL','--max-time','20',url,'-o',str(p)],check=True)
 return p.read_bytes()
def run():
 claims={}
 for f in ('CIK0001467858','CIK0001467858-submissions-001'):
    x=json.loads(get('https://data.sec.gov/submissions/'+f+'.json',f+'.json'))
    if 'filings' in x:x=x['filings']['recent']
    for t,d,a,n,fd in zip(x['form'],x['reportDate'],x['accessionNumber'],x['primaryDocument'],x['filingDate']):
        if t!='10-Q' or not '2014'<=d[:4]<='2022' or d[5:7]!='09':continue
        url='https://www.sec.gov/Archives/edgar/data/1467858/'+a.replace('-','')+'/'+n
        try:doc=html.fromstring(get(url,'gm06'+d))
        except Exception as e:print(e);continue
        for tab in doc.xpath('//table'):
            tx=[' '.join(' '.join(t.itertext()).split())for t in tab.xpath('.//tr')]
            s=' '.join(tx).lower()
            if 'total assets'in s and 'liabilities'in s and 'debt'in s and 'current assets' in s:
                 claims[d[:4]]=dict(url=url,filed=fd,accn=a,end=d,rows=tx)
                 print(d,[x for x in tx if re.search('debt|automotive|gm financial',x,re.I)],flush=True);break
 Path(__file__).with_name('gm.json').write_text(json.dumps(claims))
if __name__=='__main__':run()
