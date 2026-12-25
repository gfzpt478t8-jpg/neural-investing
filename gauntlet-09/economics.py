from inputs import get,save
from model import nearest
import numpy as np
from scipy.stats import t
from collections import defaultdict
def stats(v):
 v=np.array(v,dtype=float);n=len(v)
 if not n:return None
 mean=v.mean();ci=t.ppf(.975,n-1)*v.std(ddof=1)/np.sqrt(n)if n>1 else None
 return dict(n=n,avg=mean,lo=mean-ci if n>1 else None,hi=mean+ci if n>1 else None,wins=int((v>0).sum()))
def label(data):
 book=defaultdict(list)
 for r in get('sec/panel.json.gz'):book[r['cik']].append(r)
 inv=get('invest/data.json.gz')
 for x in data:
  y=x['y'];x.update(realM=None,realG=None,realB=None)
  if y>2022:continue
  t=nearest(book[x['cik']],x['end'],3,f'{y+3}-09-30')
  if not t:continue
  x.update(realM=t['m'],realG=(t['s']/x['s'])**(1/3)-1,outcome=t['id'],known=t['filed'])
  a,b=[inv.get(i,{}).get('ic')for i in [x['annual'],t['id']]]
  if a!=None and b!=None and x['needB']!=None and t['s']>x['s']*1.03:
   x.update(realB=(b-a)/(t['s']-x['s']),deltaIC=b-a)
 return data
def diagnostics(a):
 eligible=[x for x in a if x['y']<=2022];out=dict(due=len(eligible))
 for label,actual,pred,naive,hurdle in [('margin','realM','M','m','need'),('growth','realG','G','g','needG'),('investment','realB',None,None,'needB')]:
  ls=[r for r in eligible if r[actual]!=None and r[hurdle]!=None]
  if not ls:continue
  years=[]
  for y in sorted(set(r['y'] for r in ls)):
   u=[r for r in ls if r['y']==y]
   def z(k):return np.array([r[k]for r in u])
   truth,h=z(actual),z(hurdle);p=z(pred) if pred else np.ones(len(u))*2/3
   error=truth-h;hit=(error*(p-h)>0)
   q=dict(y=y,n=len(u),hits=hit.sum(),hit=hit.mean(),bias=error.mean(),mae=abs(p-truth).mean(),impliedMAE=abs(error).mean(),
     above=(error>0).mean())
   if naive:
    n=z(naive);q.update(baseMAE=abs(n-truth).mean(),improve=(abs(n-truth)-abs(p-truth)).mean(),baseHit=(error*(n-h)>0).mean(),hitDelta=hit.mean()-(error*(n-h)>0).mean())
   years.append(q)
  out[label]=dict(n=len(ls),annual=years,stats={k:stats([r[k]for r in years])for k in years[0]if k not in ('n','hits','y')})
  if label=='margin':
   hits=sum(r['hits'] for r in years);out['bounds']=[hits/len(eligible),(hits+len(eligible)-len(ls))/len(eligible)]
 return out
