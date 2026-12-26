"""Recompute annual spreads, matched balance and filing lags separately."""
from inputs import get,save
from statistics import mean,median
from collections import defaultdict
from datetime import date
from math import isclose
from annual import summary
sales=get('sales.json')
h=[s for s in sales['stats'].values()if s['clean']]
assert len(h)==10 and not any(s['diff']for s in h)
assert sum(r['count']for r in h)==882 and len(sales['sales'])==178
panel=get('panel.json.gz')
book={(x['y'],x['cik']):x for x in panel['cohort']}
assert len(book)==1664
allpairs=get('pairs.json.gz')
res=get('annual.json')
for k,rows in allpairs.items():
 grouped=defaultdict(list)
 for row in rows:
  r=row['case'];others=row['peers'];y=r['y']
  assert 0<len(others)<=3 and all(t['y']==y and t['cik']!=r['cik'] for t in others)
  assert len({x['cik']for x in others})==len(others)
  for a in [r]+others:
   assert a['factor']==book[y,a['cik']]['factor']
   if a['fy1']:assert a['fy1']['filed']>a['entry']
  if k=='impair':
   assert r['imp']>=.02 and r['change']<=-.03
   assert all((a['imp']==None or a['imp']<.02) and a['change']<=-.03 for a in others)
  if k=='sale':
   assert r['sale'] and y!=2021 and all(not a['sale'] for a in others)
  buy=r['factor'];sell=mean(t['factor']for t in others)
  if k=='accrual':buy,sell=sell,buy
  grouped[y].append(buy*.999/1.001-sell)
 assert isclose(mean(mean(g) for g in grouped.values()),res[k]['net']['avg'],abs_tol=1e-10)
 assert not res[k]['passed']
timing=[];b=defaultdict(list)
for row in allpairs['impair']:
 r=row['case'];comparisons=[a for a in row['peers']if a['fy1']]
 if r['fy1']and comparisons:
  timing.append((date.fromisoformat(r['fy1']['end'])-date.fromisoformat(r['entry'])).days)
  start=r['m']-mean(a['m']for a in comparisons)
  end=r['fy1']['m']-mean(a['fy1']['m']for a in comparisons)
  diff=r['change']-mean(a['change']for a in comparisons)
  b[r['y']].append((start,end,diff,end-start,end-start+diff))
balance={s:summary([mean(a[j]for a in g)for g in b.values()])for j,s in enumerate(['initial','ending','drop','rebound','twoYear'])}
assert isclose(balance['rebound']['avg'],res['impair']['delta']['avg'])
save('audit.json',dict(balance=balance,daysMedian=median(timing),withinTwo=sum(d<=2 for d in timing),
  missingImp=sum(a['imp']==None for row in allpairs['impair']for a in row['peers'])))
assert not get('deletions/results.json')['passed']
print('Verified all comparisons. No mechanism passes.')
