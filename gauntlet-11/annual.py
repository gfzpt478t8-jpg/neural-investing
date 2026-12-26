from datetime import date
from collections import defaultdict
from statistics import mean,median,stdev
import numpy as np
from scipy.stats import rankdata,t
from inputs import get,save
from holdings import shares
D=date.fromisoformat
styles=['cap','m','g','value','mom','low','change']
def average(xs):
 a=[v for v in xs if v is not None]
 return mean(a) if a else None

def records():
 p=get('panel.json.gz')
 charge=get('charges/data.json')
 annual={x['id']:x for x in p['accounts']}
 by=defaultdict(list)
 for a in annual.values():by[a['cik']].append(a)
 h=get('sales.json')
 link=get('links.json')
 sold={(r['y'],link[r['cusip']]):r for r in h['sales']if r['cusip']in link}
 seen=set()
 for r in sorted(p['cohort'],key=lambda x:(x['y'],x['cik'])):
  y=r['y'];k=r['annual'];ci=r['cik'];cut=f'{y}-12-20'
  lag=annual[r['lag']];cur=annual[k];x=charge[k];cash=p['cash'][k]
  assert lag['cik']==cur['cik']==ci==x['cik']==cash['cik']
  assert lag['filed']<=cut and x['filed']==cur['filed']==cash['filed']==r['filed']<=cut<r['entry']
  assert cur['m']==r['m'] and cur['s']==r['s']>0
  r['age']=(D(r['entry'])-D(r['filed'])).days
  r['change']=r['m']-lag['m']
  r['imp']=None if x['impairment'] is None else x['impairment']/r['s']
  r['cfo']=None if cash['cfo'] is None else cash['cfo']/r['s']
  r['fcf']=None if r['cfo'] is None or cash['capex'] is None else (cash['cfo']-cash['capex'])/r['s']
  r['clean']=h['stats'][str(y)]['clean']
  sale=sold.get((y,r['ticker']))
  r['sale']=sale
  if sale:
   q=get(f'api/viking{y}.json')
   assert all(a['cusip'][:6]!=sale['cusip'][:6] and a['nameOfIssuer'][:4]!=sale['name'][:4] for a in q['holdings'] if not a.get('putCall'))
  r['fresh']=k not in seen
  seen.add(k)
  for n in [1,2]:
   future=[z for z in by[ci] if abs((D(z['end'])-D(r['end'])).days-n*365)<=45 and z['filed']>r['entry']]
   nxt=min(future,key=lambda z:z['filed'],default=None)
   r['fy'+str(n)]=nxt
   r['delta'+str(n)]=None if not nxt else nxt['m']-r['m']
  yield r

def signal(r,key):
 if key=='sale':return bool(r['sale']) if r['clean'] else None
 if not r['fresh']:return None
 drop=r['change']<=-.03
 large=r['imp'] is not None and r['imp']>=.02
 if key=='impair':return large if drop else None
 if key=='all':return large
 if key=='cash':return r['fcf']>=.05 if drop and r['fcf'] is not None else None
 if key=='accrual':return r['cfo']<.5*r['m'] if r['m']>=.10 and r['cfo'] is not None else None
 raise KeyError(key)

def summary(vals):
 a=[x for x in vals if x is not None]
 n=len(a)
 if n<2 or not stdev(a):return dict(n=n,avg=average(a),ci=None,p=None,adjusted=None)
 se=stdev(a)/n**.5
 m=mean(a);band=t.ppf(.975,n-1)*se
 prob=2*t.sf(abs(m)/se,n-1)
 return dict(n=n,avg=m,positive=sum(x>0 for x in a),ci=[m-band,m+band],p=prob,adjusted=min(1.,5*prob))

def match(rows,key):
 flags=[signal(r,key) for r in rows]
 ix=[i for i,f in enumerate(flags) if f]
 pool=[i for i,f in enumerate(flags) if f is False]
 if not ix:return [],None
 # Standalone normalization uses full cross-section, separate from the conditional pairs.
 z=np.column_stack([rankdata([r[k]for r in rows])/len(rows)for k in styles])
 sic=np.array([r['industry'] for r in rows])
 X=np.column_stack([sic==s for s in sorted(set(sic))]+[z[:,:6]])
 vec=np.array([float(bool(v))for v in flags])
 w=vec-X@np.linalg.lstsq(X,vec,rcond=None)[0]
 neutral=None
 if w.max()>1e-10:
  w/=w.clip(0).sum()
  assert np.max(abs(w@X))<1e-8
  neutral=float(w@np.array([a['factor'] for a in rows]))
 pairs=[]
 for i in ix:
  r=rows[i]
  def dist(j):return (sic[j]!=sic[i],sic[j]//10!=sic[i]//10,float(sum((z[j]-z[i])**2)),rows[j]['cik'])
  ctrl=[rows[j]for j in sorted(pool,key=dist)[:3]]
  if not ctrl:continue
  item=dict(case=r,peers=ctrl,same=sum(a['industry']==r['industry']for a in ctrl)/len(ctrl))
  for col in ['factor','delta1','delta2','change','m']:
   base=average([a[col] for a in ctrl])
   item['base_'+col]=base
   item[col]=r[col]-base if base is not None and r[col] is not None else None
  pairs.append(item)
 return pairs,neutral

def study(rows,key):
 sign=-1 if key=='accrual' else 1
 pairs=[];years=[];n=sum(bool(signal(r,key))for r in rows)
 for y in sorted(set(r['y']for r in rows)):
  group=[r for r in rows if r['y']==y]
  a,w=match(group,key)
  if not a:continue
  pairs+=a
  def avg(col):return average([p[col] for p in a])
  # Buy the favored leg net of transaction costs. Free alternative. Also stress both legs.
  buy=mean(p['case']['factor']if sign>0 else p['base_factor'] for p in a)
  other=mean(p['base_factor']if sign>0 else p['case']['factor']for p in a)
  econ=[p for p in a if p['delta1'] is not None]
  years.append(dict(year=y+1,n=len(a),observed=len(econ),case=average([p['case']['delta1']for p in econ]),
   peers=average([p['base_delta1']for p in econ]),delta=avg('delta1'),later=avg('delta2'),
   gross=avg('factor'),net=buy*999/1001-other,stress=buy*999/1001-other*1001/999,
   neutral=None if w is None else sign*w-.004,decline=avg('change'),margin=avg('m')))
 def stats(col):return summary([a[col]for a in years])
 base=stats('net');eco=stats('delta');neutral=stats('neutral')
 later=average([a['net']for a in years if a['year']>=2021])
 skip=average(sorted(a['net']for a in years)[:-1])
 gates=dict(sample=len(pairs)>=30 and len(years)>=8,returns=bool(base['ci'] and base['ci'][0]>0 and base['adjusted']<.05),
  economics=bool(key!='sale' and eco['ci'] and min(sign*v for v in eco['ci'])>0),
  neutral=bool(neutral['avg'] and neutral['avg']>0),late=bool(later and later>0),omitBest=bool(skip and skip>0))
 cases=[p['case']for p in pairs]
 result=dict(events=n,matched=len(pairs),firms=len(set(r['cik']for r in cases)),exits=sum(r['exit']for r in cases),
  virgin=sum(r['virgin']for r in cases),age=median(r['age']for r in cases),same=mean(p['same']for p in pairs),
  observed=sum(a['observed'] for a in years),available=sum(r['fy1'] is not None for r in cases),
  ended=sum(r['fy1'] is not None and r['fy1']['end']<=r['entry'] for r in cases),
  late=later,omitBest=skip,gates=gates,passed=all(gates.values()),annual=years,
  **{col:stats(col)for col in ['net','gross','stress','neutral','case','peers','delta','later','decline','margin']})
 return result,pairs

if __name__=='__main__':
 rows=list(records())
 assert len(rows)==len(set((r['cik'],r['y'])for r in rows))
 results={};pairs={}
 for key in ('impair','cash','accrual','sale','all'):
  x,pairs[key]=study(rows,key)
  results[key]=x
  print(key,x['events'],x['matched'],x['observed'],len(x['annual']),*[round(x[k]['avg']*100,2)for k in ['net','neutral','case','peers','delta','later','decline']],x['passed'])
 save('annual.json',results)
 save('pairs.json.gz',pairs)
