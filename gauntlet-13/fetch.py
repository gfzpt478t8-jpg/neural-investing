"""Rebuild quarterly extracts for the pre-existing G09 sample from SEC Companyfacts."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from datetime import date
import threading,subprocess,time,json,gzip,sys
from inputs import get,save
cache=Path(sys.argv[1])
cache.mkdir(exist_ok=True,parents=True)
lock=threading.Lock()
def read(cik):
 dest=cache/(cik+'.gz')
 if dest.exists():return
 url='https://data.sec.gov/api/xbrl/companyfacts/CIK%010d.json'%int(cik)
 with lock:time.sleep(.35)
 raw=subprocess.check_output(['curl','-fsSL','--retry','3','--max-time','60',url])
 doc=json.loads(raw)
 assert int(doc['cik'])==int(cik)
 facts=[]
 for tag in ['EarningsPerShareDiluted','NetIncomeLoss','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet','Revenues']:
  for r in doc['facts']['us-gaap'].get(tag,{}).get('units',{}).get('USD/shares' if tag.startswith('Earnings') else 'USD',[]):
   if r['form']!='10-Q' or not r.get('start')or not '2012'<=r['filed']<'2027':continue
   if 76<=(date.fromisoformat(r['end'])-date.fromisoformat(r['start'])).days<=105:
    facts.append([r['accn'],r['filed'],r['start'],r['end'],tag,r['val']])
 save(str(dest),dict(facts=facts,url=url,sha256=sha256(raw).hexdigest()))
ids=sorted(set(r['cik']for r in get('universe.json.gz')))
with ThreadPoolExecutor(8)as pool:
 list(pool.map(read,ids))
save('quarterly.json.gz',{c:get(cache/(c+'.gz'))for c in ids})
