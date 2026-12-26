"""One fixed fit. No return outcomes enter the estimator or the choice of holdings."""
from inputs import get,save
from collections import defaultdict
from statistics import mean
import numpy as np
from sklearn.linear_model import LogisticRegression

def fit(data):
 train=np.array([r['train']and r['cut']<'2021'and r['hit']!=None for r in data])
 y=np.array([r['hit']for r in data if r['train']and r['cut']<'2021'and r['hit']!=None])
 assert len(set(r['ci']for r in data if r['train'])&set(r['ci']for r in data if not r['train']))==0
 assert not set(r['t']for r in data if r['train'])&set(r['t']for r in data if not r['train'])
 prior=float(y.mean())
 for r in data:
  r['base']=(r['wins']+4*prior)/(r['n']+4)
  r['x'].update(rate=r['base']if r['n']else None,previous=r['last'])
 info={'trainingN':len(y),'issuers':len({r['ci']for r,u in zip(data,train)if u}),'prior':prior}
 for name,exclude in [('engine',set()),('restricted',{'rate','previous'}),('noBroker',{'broker'}),('core',{'broker','position','guidance'})]:
  fields=sorted(set(data[0]['x'])-exclude)
  raw=np.array([[r['x'][k] for k in fields]for r in data],dtype=float)
  lo,hi=np.nanpercentile(raw[train],[1,99],axis=0)
  # Rare inputs use observed distribution rather than zeros for missing values.
  trimmed=np.clip(raw,lo,hi)
  mu=np.nanmean(trimmed[train],axis=0);sd=np.nanstd(trimmed[train],axis=0)
  sd[sd<1e-10]=1
  X=np.column_stack([np.nan_to_num((trimmed-mu)/sd),np.isnan(raw).astype(float)])
  assert np.isfinite(mu).all()
  model=LogisticRegression(C=.1,max_iter=1000,tol=1e-10).fit(X[train],y)
  preds=model.predict_proba(X)[:,1]
  for r,v in zip(data,preds):r[name]=float(v)
  info[name]=dict(fields=fields,low=lo.tolist(),high=hi.tolist(),center=mu.tolist(),scale=sd.tolist(),coefficients=model.coef_[0].tolist(),intercept=float(model.intercept_[0]))
 return info
def assign(rows):
 for name in ['base','engine','restricted','noBroker','core']:
  a=sorted(rows,key=lambda r:(-r[name],r['t']))
  k=max(1,len(a)//5)
  for i,r in enumerate(a):r[name+'Leg']=1 if i<k else -1 if i>=len(a)-k else 0
 return rows
if __name__=='__main__':
 data=get('panel.json.gz')
 info=fit(data)
 targets=defaultdict(list)
 for row in data:
  if row['cut']>='2021' and not row['train']:targets[row['cut']].append(row)
 out={d:assign(v)for d,v in targets.items()}
 print('model',info['trainingN'],info['issuers'],len(out))
 save('fit.json',info)
 save('predictions.json.gz',out)
