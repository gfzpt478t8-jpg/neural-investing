"""Reconstruct calendar spreads from the event ledger without the scoring module."""
from collections import defaultdict
from statistics import mean
from math import isclose
from inputs import get
data=get('matched.json.gz')
results=get('results.json')
audit=get('audit.json.gz')
cases=get('guidance/pairs.json')
assert len(cases)==249
assert sum(r['prior_warning']for r in cases if r['actual']<r['low'])==6
original=get('sources.json')['financeapis']['earnings_exhibit']
assert next(r['actual']for r in cases if r['accession']==original['accession'])==original['reportedUsdMillions']
for k,rows in audit.items():
 b=defaultdict(lambda:{1:[],-1:[]})
 for a in rows:
  d=a['d'];t=a['t'];s=a['s']
  p=data['ledger'][d+'/'+t]
  assert data['dates'][p[0]-1]<=d<data['dates'][p[0]]
  assert t not in p[1]and len(set(p[1]))==5
  if None in (p[4][0],p[4][2]):
   assert a['month']is None
   continue
  excess=(p[4][0]-p[4][2])/10000000
  assert isclose(excess,a['month'],abs_tol=1e-12)
  b[d[:4]][s].append(excess)
 r=results[k]['month']
 both={y:mean(x[1])-mean(x[-1])-.004 for y,x in b.items() if x[1]and x[-1]}
 assert r['n']==len(both) and isclose(mean(both.values()),r['avg'],abs_tol=1e-12)
 assert all(isclose(v,r['years'][y],abs_tol=1e-12)for y,v in both.items())
 assert not results[k]['passes']
assert results['consensus']['month']['nobs']==4333
assert len({(x['d'],x['t']) for x in audit['consensus']})==4364
assert get('checks.json')['overlap']==dict(n=579,agree=536,ties=19)
print('Verified all dates, matched control identities, annual spreads, data overlaps and decision gates.')
