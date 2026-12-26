"""Exploratory comparisons. These do not replace the frozen tests."""
from collections import defaultdict
from statistics import mean
from annual import records,signal,summary,average,save,get

def stress(events,key):
 by=defaultdict(list)
 for r,peers in events:
  if not peers:continue
  change=average([p['delta1']for p in peers])
  delta=None if r['delta1'] is None or change is None else r['delta1']-change
  a,b=r['factor'],mean(p['factor']for p in peers)
  if key=='accrual':a,b=b,a
  by[r['y']].append((a*999/1001-b,delta,r['change']-mean(p['change']for p in peers),r['m']-mean(p['m']for p in peers)))
 return dict(n=sum(map(len,by.values())),observed=sum(x[1]!=None for g in by.values()for x in g),**{
  field:summary([average([x[i]for x in g])for g in by.values()])for i,field in enumerate(['net','recovery','drop','margin'])})

def check(rows,key,pairs):
 matched=[(p['case'],p['peers'])for p in pairs]
 result=dict(sameSIC=stress([(r,[c for c in ctrl if r['industry']==c['industry']])for r,ctrl in matched],key),
  newFY=stress([(r,[c for c in ctrl if c['fy1']and c['fy1']['end']>c['entry']])for r,ctrl in matched if r['fy1']and r['fy1']['end']>r['entry']],key),
  first=stress([(r,c) for i,(r,c)in enumerate(matched) if r['cik'] not in {a['cik']for a,b in matched[:i]}],key))
 if key=='sale':
  result['leaveIssuerOut']={r['ticker']:stress([(a,b)for a,b in matched if a['cik']!=r['cik']],key)['net']['avg']for r,c in matched}
 else:
  pool=[x for x in rows if signal(x,key) is False]
  def close(r):
   ok=[c for c in pool if r['y']==c['y'] and abs(r['change']-c['change'])<=.05 and abs(r['m']-c['m'])<=.05]
   return sorted(ok,key=lambda c:(c['industry']!=r['industry'],(c['m']-r['m'])**2+(c['change']-r['change'])**2))[:3]
  result['similar']=stress([(r,close(r))for r,_ in matched],key)
 return result
if __name__=='__main__':
 rows=list(records())
 out={k:check(rows,k,p)for k,p in get('pairs.json.gz').items()}
 save('diagnostics.json',out)
 for k,x in out.items():
  print(k,[(f,t['n'],*[round(100*t[q]['avg'],2)for q in ['net','recovery','drop','margin']])for f,t in x.items()if f!='leaveIssuerOut'])
 print(out['sale']['leaveIssuerOut'])
