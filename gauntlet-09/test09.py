from economics import *
from scipy.stats import rankdata
from regress import factors,fit
import sys
C=999/1001
styles=['cap','m','g','value','mom','low']
def arrays(a):
 def rank(k):return (rankdata([r[k]for r in a])-(len(a)+1)/2)/len(a)
 ind=np.array([r['industry']for r in a])
 industry=np.column_stack([ind==k for k in sorted(set(ind))])
 z=np.column_stack([rank(k)for k in styles])
 return rank,industry,z
def res(t,X):
 w=t-X@np.linalg.lstsq(X,t,rcond=None)[0]
 assert w.max()>1e-10
 w/=w.clip(0).sum()
 assert np.max(abs(w@X))<1e-8
 return w
def path(a,w):
 z=np.cumprod([r['monthly'] for r in a],axis=1)
 def leg(v):
  p=v@z/1.001;p[-1]*=.999
  return p/np.r_[1,p[:-1]]-1
 return leg(w.clip(0))-leg((-w).clip(0))
def assess(data,style=False,storeWeights=False):
 annual=[];missing=[];series={k:[]for k in ('gap','naive','delta')};paths=[]
 for y in range(2014,2025):
  a=[r for r in data if r['y']==y]
  if not a:missing.append(y+1);continue
  rank,ind,z=arrays(a)
  X=np.column_stack([np.ones(len(a)) if style else ind,z]);df=len(a)-np.linalg.matrix_rank(X)
  if df<5:missing.append(y+1);continue
  w=res(rank('gap'),X);b=res(rank('naive'),X)
  ws=dict(gap=w,naive=b,delta=w-b,easy=res(rank('easy'),X),hard=res(rank('hard'),X),raw=res(rank('gap'),np.ones((len(a),1))),industry=res(rank('gap'),ind))
  f=np.array([r['factor']for r in a]);ex=np.array([r['exit']for r in a])
  row=dict(year=y+1,n=len(a),df=df,exits=ex.sum(),maxExposure=max(abs(w@X)),maxWeight=max(abs(w)),effective=2/(w@w),
           adverse=w@(f*np.where(ex,1-.25*np.sign(w),1))*C,long=w.clip(0)@f*C-1,short=(-w).clip(0)@f*C-1)
  row.update({k:v@f*C for k,v in ws.items()})
  for i,r in enumerate(a):
   if storeWeights:r.update(weight=w[i],baseWeight=b[i],contribution=w[i]*(f[i]-1)*C)
  p=path(a,w);q=path(a,b)
  for k,v in zip(series,(p,q,p-q)):series[k].extend(v)
  paths.append(y+1);annual.append(row)
 if not annual:return dict(n=0,omitted=missing)
 out=dict(n=sum(r['n']for r in annual),names=len(set(r['cik']for r in data if r['y']+1 in paths)),exits=sum(r['exits']for r in annual),
    exposure=max(r['maxExposure']for r in annual),omitted=missing,annual=annual,stats={k:stats([r[k]for r in annual])for k in ws.keys()|{'adverse','long','short'}})
 out['late']=stats([r['gap']for r in annual if r['year']>=2021])
 out['monthly']=series
 return out
def run():
 d=label(get('forecasts.json.gz'));samples=dict(main=d,first=[r for r in d if r['first']],strict=[r for r in d if r['strict']],later=[r for r in d if r['y']>=2020],
    avoid=[r for r in d if r['held']==False])
 if __import__('pathlib').Path('extra.json.gz').exists():
  x=label(get('extra.json.gz'));samples.update(fresh=x,style=x,combined=d+x)
 out={};fits={}
 for key,a in samples.items():
  o=assess(a,key=='style',key in ('main','fresh'))
  o.update(econ=diagnostics(a),input=len(a),ids=len(set(r['cik']for r in a)));out[key]=o
  print(key,len(a),o['ids'],o['n'],o['omitted'],{k:round(s['avg']*100,3)for k,s in o.get('stats',{}).items()})
  if '--factors' in sys.argv and len(o.get('annual',[]))>=3:
   ff=factors()[np.repeat([y not in o['omitted'] for y in range(2015,2026)],12)]
   fits[key]={k:fit(np.array(v),ff)for k,v in o['monthly'].items()}
 if fits:save('fits.json',fits)
 save('results.json',out);save('audit.json.gz',samples.get('combined',d))
if __name__=='__main__':run()
