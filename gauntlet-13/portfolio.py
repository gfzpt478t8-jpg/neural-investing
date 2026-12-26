"""Simulate quarterly reconstitution and test paired differences across calendar years."""
from inputs import get,save
from statistics import mean,stdev
from math import prod
from scipy.stats import t
from datetime import date
def compound(values):return prod(1+x for x in values)-1
def interval(v):
 m=mean(v);n=len(v);se=stdev(v)/n**.5
 return dict(avg=m,ci=[m+k*t.ppf(.975,n-1)*se for k in (-1,1)],p=2*t.sf(abs(m)/se,n-1)if se else None,positive=sum(x>0 for x in v),omit=mean(sorted(v)[:-1]))

def quarter(rows):
 first=rows[0]
 gross=lambda r:1+r['ret']
 cost=lambda fee:(1-fee)/(1+fee)
 def basket(xs,fee=.001,stress=False):
  return mean(gross(r)*(.75 if stress and (r['early'] or r['missing'])else 1)for r in xs)*cost(fee)-1
 long=[x for x in rows if x['engineLeg']==1];short=[x for x in rows if x['engineLeg']==-1]
 match=mean(basket([z for z in rows if z['industry']==x['industry']]) for x in long)
 years=(date.fromisoformat(first['exit'])-date.fromisoformat(first['enter'])).days/365.25
 hedged=basket(long)-(mean(map(gross,short))/cost(.001)-1)-.02*years
 result=dict(enter=first['enter'],exit=first['exit'],n=len(rows),k=len(long),gross=basket(long,0),universe=basket(rows),
  bottom=basket(short),hedged=hedged,industry=match,adverse=basket(long,stress=True),adverseAll=basket(rows,stress=True),
  highCost=basket(long,.0025),highCostAll=basket(rows,.0025),spy=(1+first['spy'])*cost(.001)-1,early=sum(r['early']for r in rows),
  missing=sum(r['missing']for r in rows),selectedExits=sum(x['early']or x['missing']for x in long))
 for k in ('engine','base','restricted','noBroker','core'):result[k]=basket([x for x in rows if x[k+'Leg']==1])
 return result

def forecast(rows):
 obs=[r for r in rows if r['hit']!=None]
 def score(g):
  if not g:return None
  return dict(n=len(g),actual=mean(r['hit']for r in g),forecast=mean(r['engine']for r in g),
    **{k:mean((r[k]-r['hit'])**2 for r in g)for k in ['engine','base','restricted','noBroker','core']})
 return dict(all=score(obs),high=score([r for r in obs if r['engineLeg']==1]),low=score([r for r in obs if r['engineLeg']==-1]))

keys='gross universe bottom hedged industry adverse adverseAll highCost highCostAll spy engine base restricted noBroker core'.split()
def period(groups,q):
 rows=[x for k in groups for x in groups[k]]
 result={name:compound(q[d][name] for d in groups) for name in keys}
 dd=0;peak=nav=1
 for d in groups:
  nav*=1+q[d]['engine'];peak=max(peak,nav);dd=min(dd,nav/peak-1)
 result.update(mdd=dd,earnings=forecast(rows),n=len(rows),firms=len({r['ci']for r in rows}),
  coverage={k:sum(r['x'][k]!=None for r in rows)for k in rows[0]['x']},
  signalFirms={k:len({r['ci']for r in rows if r['x'][k]!=None})for k in rows[0]['x']},
  held=len({r['ci']for r in rows if r['engineLeg']==1}),
  exits=sum(q[d]['early']for d in groups),missing=sum(q[d]['missing']for d in groups),selectedExits=sum(q[d]['selectedExits']for d in groups))
 return result
def run():
 groups=get('predictions.json.gz')
 q={d:quarter(g) for d,g in groups.items()}
 years={y:period({d:v for d,v in groups.items() if int(d[:4])==y},q) for y in range(2021,2027)}
 early=period({d:v for d,v in groups.items()if d<'2026'},q)
 vals=[years[y]for y in range(2021,2026)]
 differences={k:interval([r['engine']-r[k]for r in vals]) for k in ['universe','base','spy','industry']}
 differences['forecast']=interval([r['earnings']['all']['base']-r['earnings']['all']['engine']for r in vals])
 for k,v in [('adverse','adverseAll'),('highCost','highCostAll')]:
  differences[k]=interval([r[k]-r[v]for r in vals])
 annualized={k:(1+early[k])**.2-1 for k in keys}
 gates={k:differences[k]['ci'][0]>0 for k in ['forecast','universe','base']}
 gates.update({k:differences[k]['avg']>0 for k in ['industry','highCost','adverse']})
 gates.update(omit=differences['universe']['omit']>0,positive=annualized['engine']>0,extension=years[2026]['engine']>years[2026]['universe'])
 save('results.json',dict(quarters=q,years=years,combined=early,cagr=annualized,tests=differences,gates=gates,statisticalPass=all(gates.values()),deploy=False))
 print('gates',gates)
 for y,r in list(years.items())+[('cagr',annualized)]:print(y,*(round(100*r[k],3)for k in 'engine universe base spy hedged industry restricted noBroker core'.split()))
 print('forecast',early['earnings'])
 for k,v in differences.items():print(k,*[round(x,5)for x in [v['avg'],*v['ci'],v['omit']]])
if __name__=='__main__':run()
