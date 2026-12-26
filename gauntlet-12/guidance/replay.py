"""Reconcile original management ranges and next quarterly press releases."""
from collections import Counter
from datetime import date
from pathlib import Path
import json
BASE=Path(__file__).resolve().parent
def match(rows):
 for t in sorted({x['ticker'] for x in rows}):
  previous=None
  notices=[]
  releases=sorted([x for x in rows if x['ticker']==t],key=lambda x:x['date'])
  for x in releases:
   if x['status']=='prior disclosure':
    notices.append(x['accession'])
    continue
   if x['status']=='guidance only':
    previous=x
    continue
   if x['status']!='quarter':continue
   p=previous
   previous=x
   prior=notices
   if p:prior=prior+[n['accession']for n in json.loads((BASE/'notices.json').read_text())if t==n['ticker'] and p['filed']<n['filed']<x['date']]
   notices=[]
   if not p or x.get('incomparable') or p['low'] is None:continue
   gap=(date.fromisoformat(x['date'])-date.fromisoformat(p['date'])).days
   if not (62<=gap<=122 and p['filed']<x['date']):continue
   lo,hi=p['low'],p['high']
   assert 0<lo<hi and x['actual']>0
   yield dict(**{k:x[k] for k in ('ticker','cik','date','filed','accession','actual','url')},
              **{'forecast_'+k:p[k]for k in ('date','filed','accession','url')},
              low=lo,high=hi,mid=round((lo+hi)/2,6),
              prior_warning=bool(prior),earlier_disclosures=prior)
if __name__=='__main__':
 rows=json.loads((BASE/'extract.json').read_text())
 pairs=list(match(rows))
 assert len({x['accession']for x in pairs})==len(pairs)
 print('Guidance observations',len(pairs),Counter(x['ticker']for x in pairs))
 print('Outside upper / lower bounds',sum(x['actual']>x['high']for x in pairs),sum(x['actual']<x['low']for x in pairs))
 (BASE/'pairs.json').write_text(json.dumps(pairs,separators=(',',':'),sort_keys=True)+'\n')
