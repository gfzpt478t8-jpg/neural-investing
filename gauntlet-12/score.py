from collections import defaultdict,Counter
from statistics import mean,stdev
from scipy.stats import t
from inputs import get,save
from events import collect
import math

def stats(years):
 a=list(years.values())
 n=len(a)
 if n<2 or not stdev(a):return dict(n=n,avg=mean(a)if n else None,positive=sum(v>0 for v in a),ci=None,p=None,adj=None,late=None,omit=None,years=years)
 m=mean(a);se=stdev(a)/n**.5
 p=2*t.sf(abs(m)/se,n-1)
 late=[x for y,x in years.items()if y>=2021]
 return dict(n=n,avg=m,positive=sum(v>0 for v in a),ci=[m+k*t.ppf(.975,n-1)*se for k in (-1,1)],p=p,adj=min(1.,p*5),late=mean(late)if late else None,omit=mean(sorted(a)[:-1]),years=years)

def gap(rows,field,fee=.004):
 b=defaultdict(lambda:{1:[],-1:[]})
 for x in rows:
  if x.get(field)!=None:b[int(x['d'][:4])][x['s']].append(x[field])
 z={y:mean(g[1])-mean(g[-1])-fee for y,g in sorted(b.items())if g[1]and g[-1]}
 used=[x for x in rows if int(x['d'][:4]) in z and x.get(field)!=None]
 byside=lambda s:mean([mean(b[y][s])for y in z]) if z else None
 return dict(**stats(z),nobs=len(used),firms=len(set(x['t']for x in used)),up=sum(x['s']==1 for x in used),
             high=byside(1),low=byside(-1),counts={y:[len(b[y][1]),len(b[y][-1])]for y in b})

def excess(v,which=2,loss=False):
 a,b=v[0],v[which]
 if a is None and loss:a=-10000000
 return (a-b)*1e-7 if a!=None and b!=None else None

def assess(events,market):
 rows=[]
 for e in events:
  p=market.get(e['d']+'/'+e['t'])
  if not p or not e['s']:continue
  rows.append(dict(**e,reaction=excess(p[2]),week=excess(p[3]),month=excess(p[4]),quarter=excess(p[5]),
   lag=excess(p[6]),spy=excess(p[4],1),loss=excess(p[4],loss=True),raw=p[4][0]*1e-7 if p[4][0]!=None else None))
 tests={f:gap(rows,f,0 if f in ['reaction','next']else .004)for f in ['reaction','week','month','quarter','lag','spy','loss','next','raw']}
 common=[x for x in rows if x['month']!=None and x['reaction']!=None and x['spy']!=None]
 tests['matchedSPY']=gap(common,'spy')
 tests['matchedReaction']=gap(common,'reaction',0)
 tests['matchedMonth']=gap(common,'month')
 m=tests['month']
 ok=lambda v:v!=None and v>0
 gates=dict(scale=m['nobs']>=100 and m['firms']>=20 and m['n']>=8,stat=bool(m['ci'] and m['ci'][0]>0 and m['adj']<.05),
            delay=ok(tests['lag']['avg']),late=ok(m['late']),omit=ok(m['omit']))
 tests.update(gates=gates,passes=all(gates.values()),eligible=len(rows),total=len(events),signed=sum(e['s']!=0 for e in events),
              missing=sum(e['month']==None for e in rows),missingStocks=sum(e['raw']==None for e in rows))
 if rows and 'warning'in rows[0]:
  tests['noWarning']=gap([e for e in rows if not e['warning']],'month')
 return tests,rows

def run():
 events=collect()
 ledger=get('matched.json.gz')['ledger']
 results={};audit={}
 for k,p in events.items():
  r,a=assess(p,ledger)
  results[k]=r;audit[k]=a
  m=r['month']
  print(k,len(a),m['nobs'],m['up'],m['firms'],m['n'],*[round(100*v,2) if v!=None else None for v in [r[f]['avg']for f in ['reaction','week','month','quarter','lag','spy','next']]+[m['late'],m['omit']]],round(m['adj'],3)if m['adj']!=None else None)
 save('results.json',results)
 save('audit.json.gz',audit)
if __name__=='__main__':run()
