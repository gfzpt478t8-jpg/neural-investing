"""Exploratory forecast validation. Fit on outcomes publicly observable before each test year."""
from inputs import get,save
from statistics import mean
from score import stats,gap
from collections import defaultdict
from datetime import date
D=date.fromisoformat
def forecast(a):
 g=defaultdict(list)
 for t,d,b,v in a:g[t].append((d,v-b))
 pairs=[]
 for t,p in g.items():
  p.sort()
  for (d,x),(d2,z) in zip(p,p[1:]):
   if x!=0 and 60<=(D(d2)-D(d)).days<=125:pairs.append((d,d2,x>0,int(z>0),t))
 years={};outs=[]
 for y in range(2017,2026):
  train=[x for x in pairs if x[1]<str(y)]
  test=[x for x in pairs if x[0][:4]==str(y)]
  assert max(r[1]for r in train)<min(r[0]for r in test)
  def prob(a):return mean(x[3]for x in a)
  flat=prob(train)
  cond={b:prob([r for r in train if r[2]==b])for b in (True,False)}
  history=defaultdict(list)
  for a in train:history[a[4]].append(a[3])
  def issuer_loss(x):
   h=history[x[4]]
   base=(sum(h)+4*flat)/(len(h)+4)
   change=cond[x[2]]-flat
   comb=max(0,min(1,base+change))
   return (base-x[3])**2-(comb-x[3])**2
  loss=lambda x:(flat-x[3])**2-(cond[x[2]]-x[3])**2
  years[y]=dict(n=len(test),train=len(train),p=flat,afterBeat=cond[True],afterMiss=cond[False],
   base=mean((flat-x[3])**2 for x in test),conditional=mean((cond[x[2]]-x[3])**2 for x in test),
   gain=mean(loss(x)for x in test),issuerGain=mean(issuer_loss(x)for x in test))
  outs+=test
 return dict(n=len(outs),years=years,issuer=stats({y:v['issuerGain']for y,v in years.items()}),stats=stats({y:v['gain']for y,v in years.items()}),
   base=mean(x['base']for x in years.values()),conditional=mean(x['conditional']for x in years.values()))

if __name__=='__main__':
 a=get('audit.json.gz')
 src=get('consensus.json.gz')['data']
 hits={(x['t'],x['d']):x['s']for x in a['eps']}
 common=[(k,d,int(v>b)-int(v<b),hits[k,d])for k,d,b,v in src if (k,d)in hits]
 result=dict(forecast=forecast(src),overlap=dict(n=len(common),agree=sum(x==y for t,d,x,y in common),ties=sum(not x for t,d,x,y in common)))
 result['noNCLH']=gap([e for e in a['targets']if (e['t'],e['d'])!=('NCLH','2020-02-10')],'month')
 ctx=get('positions.json')
 for k in ('consensus','quarterly'):
  rows=[r for r in a[k] if r['d'][:4]in ctx]
  clean=[r for r in rows if r['t']not in ctx[r['d'][:4]]['top']]
  result[k]=dict(known=gap(rows,'month'),excluding=gap(clean,'month'),removed=len(rows)-len(clean))
 save('checks.json',result)
 f=result['forecast']
 print(f['n'],f['base'],f['conditional'],f['stats'])
 print(result['overlap'])
 for k in ['consensus','quarterly']:print(k,result[k]['removed'],result[k]['known']['avg'],result[k]['excluding']['avg'])
