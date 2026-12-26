from collections import defaultdict
from statistics import mean
from math import prod,isclose
from inputs import get,save
from predict import predict
from portfolio import compound
from model import assign

def validate(data,signals,fit,summary):
 training=[r for r in data if r['cut']<'2021' and r['train'] and r['hit']!=None]
 assert len(training)==fit['trainingN'] and max(r['ann']for r in training)<'2021'
 assert not {r['t']for r in training}&{r['t']for g in signals.values()for r in g}
 assert not {r['ci']for r in training}&{r['ci']for g in signals.values()for r in g}
 for row in data:
  assert all(not row[f] or row[f]<row['cut'] for f in ('valuationDate','lastDate','filing','fiscal'))
  assert row['cut']<=row['enter']<=row['mark']<=row['exit']
  if row['ann']:assert row['enter']<row['ann']<row['exit']
 for d,group in signals.items():
  assert len(group)==len(set(r['ci']for r in group))
  for r in group:
   only={k:r[k]for k in ('x','wins','n','t','last')}
   for key in ['engine','restricted','noBroker','core']:
    assert isclose(predict(only,fit,key)['probability'],r[key],abs_tol=1e-12)
  longs=sorted(group,key=lambda r:(-r['engine'],r['t']))[:len(group)//5]
  q=summary['quarters'][d]
  assert {x['t']for x in longs}=={x['t']for x in group if x['engineLeg']==1}
  assert isclose(mean(1+x['ret']for x in longs)*999/1001-1,q['engine'],abs_tol=1e-12)
  assert isclose((1+group[0]['spy'])*999/1001-1,q['spy'],abs_tol=1e-12)
  assert all(abs(q[k])<1 for k in ('engine','spy','universe'))
 for k,raw in get('providers.json.gz').items():
  assert raw['finance']['filings']==raw['form']['filings']
  assert raw['finance']['values']==raw['form']['values']
  h=get_book[k]
  assert h['id']==raw['finance']['filings'][0]['accession']
  if not h['amended']:assert raw['finance']['values']==h['values']
 positions=[r for d,g in signals.items() if d<'2026' for r in g if r['engineLeg']==1]
 assert len(positions)==490
 assert sum((1+x['ret'])*999/1001>1 for x in positions)==285
 assert sum(x['hit']==1 and (1+x['ret'])*999/1001<1 for x in positions)==179
 print('Verified score reconstruction without target fields, dates, issuer separation, allocation, costs, SPY and 13F reconciliation.')

def sensitivity(groups):
 n=len(groups);ret=defaultdict(list)
 spy=prod(1+rows[0]['spy']for rows in groups.values())*999/1001
 for d,allrows in groups.items():
  def net(a):return mean(1+x['ret']for x in a)*999/1001-1
  for s,a in [('full',allrows),('known',[dict(x)for x in allrows if x['n']>0])]:
   assign(a)
   ret[s+'Universe'].append(net(a))
   for key in ['engine','base','restricted']:
    ret[s+key].append(net([x for x in a if x[key+'Leg']==1]))
 return dict(spyHold=spy**(4/n)-1,**{k:prod(1+v for v in a)**(4/n)-1 for k,a in ret.items()})
if __name__=='__main__':
 get_book=get('holdings.json.gz')
 a=get('predictions.json.gz')
 validate(get('panel.json.gz'),a,get('fit.json'),get('results.json'))
 stats={k:sensitivity({d:r for d,r in a.items()if (d<'2026')==early})for k,early in [('main',True),('extension',False)]}
 print(stats)
 save('sensitivity.json',stats)
