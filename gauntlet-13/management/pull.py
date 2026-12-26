"""Reacquire raw SEC documents in a separate cache. Only numeric observations are distributed."""
import json,re,subprocess,sys,time,threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from hashlib import sha256
from lxml import html
FIRMS=dict(AMAT=6951,NTAP=1002047,FFIV=1048695,TER=97210,QRVO=1604778,MCHP=827054,ON=1097864,JNPR=1043604,ADI=6281,LRCX=707549)
CACHE=Path(sys.argv[1]) if len(sys.argv)>1 else Path('cache')
CACHE.mkdir(exist_ok=True)
gate=threading.Lock()
def read(url):
 name=CACHE/url.rsplit('/',1)[1]
 if not name.exists():
  with gate:time.sleep(.25)
  response=subprocess.run(['curl','-fsSL','--max-time','35','--retry','1',url],capture_output=True)
  if response.returncode:
   print('failed',url,response.stderr[:120],flush=True);return b''
  name.write_bytes(response.stdout)
 return name.read_bytes()

def history(t):
 cik=FIRMS[t];base='https://data.sec.gov/submissions/'
 d=json.loads(read(base+f'CIK{cik:010d}.json'))
 parts=[d['filings']['recent']]+[json.loads(read(base+x['name']))for x in d['filings']['files'] if x['filingTo']>='2013-10-01']
 out=[]
 for r in parts:
  for i,s in enumerate(r['items']):
   f=r['filingDate'][i];date=r['reportDate'][i]
   if '2.02'not in s or not ('2013-10-01'<=date<='2026-12-20')or r['form'][i]!='8-K':continue
   a=r['accessionNumber'][i]
   url=f"https://www.sec.gov/Archives/edgar/data/{cik}/{a.replace('-','')}/{a}.txt"
   out.append(dict(ticker=t,cik=str(cik),date=date,filed=f,accession=a,url=url))
 print(t,len(out),flush=True)
 return sorted(out,key=lambda r:r['date'])

def release(x):
 raw=read(x['url'])
 if not raw:return
 matched=[]
 for d in raw.split(b'<DOCUMENT>'):
  typ=re.search(b'<TYPE>([^\\r\\n]+)',d[:200])
  if typ and typ.group(1).upper().startswith(b'EX-99'):
   fname=re.search(b'<FILENAME>([^\\r\\n]+)',d[:600]).group(1).decode().strip()
   body=d.split(b'<TEXT>')[-1].split(b'</TEXT>')[0]
   txt=' '.join(html.fromstring(body.decode("utf-8","replace")).itertext())
   matched.append((fname,' '.join(txt.replace('\xa0',' ').replace('−','-').split())))
 if matched:
  (CACHE/(x['accession']+'.json')).write_text(json.dumps(matched))

if __name__=='__main__':
 with ThreadPoolExecutor(12)as pool:
  rows=[r for part in pool.map(history,FIRMS)for r in part]
  (CACHE/'index.json').write_text(json.dumps(rows))
  list(pool.map(release,rows))
