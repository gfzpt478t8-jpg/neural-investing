from samples import *
import numpy as np,sys
from scipy.stats import rankdata,t,binomtest
from regress import fit,factors
from statistics import mean
from pathlib import Path
C=999/1001
def save(k,d):
 s=json.dumps(d,allow_nan=False,default=lambda x:x.item(),sort_keys=True)
 if k=='weights':gzip.open(k+'.json.gz','wt').write(s)
 else:Path(k+'.json').write_text(s)
def summary(a):
 v=np.array(a);n=len(v);m=v.mean();ci=t.ppf(.975,n-1)*v.std(ddof=1)/math.sqrt(n)
 return dict(avg=m,lo=m-ci,hi=m+ci,wins=sum(v>0),p=binomtest(sum(v>0),n).pvalue,drop=(sum(v)-max(v))/(n-1))
def vector(a,k):return np.array([x[k] for x in a])
def rank(a,k):return (rankdata(vector(a,k))-(len(a)+1)/2)/len(a)
def scale(w):
 assert abs(w.sum())<1e-8 and w.max()>1e-8
 return w/w.clip(0).sum()
def thirds(a,k):
 ids=sorted(range(len(a)),key=lambda i:(-a[i][k],a[i]['key']))
 w=np.zeros(len(a));m=len(a)//3
 w[ids[:m]]=1/m;w[ids[-m:]]=-1/m
 return w
def controls(a):
 groups=vector(a,'industry')
 return np.column_stack([*(groups==g for g in np.unique(groups)),*(rank(a,k)for k in ['cap','m','g','value','mom'])])
def neutral(v,X):
 w=scale(v-X@np.linalg.lstsq(X,v,rcond=None)[0])
 assert max(abs(w@X))<1e-8
 return w
def drift(a,w):
 z=np.cumprod(np.array([r['monthly'] for r in a]),axis=1)
 def leg(v):
  p=v@z/1.001;p[-1]*=.999
  return p/np.r_[1,p[:-1]]-1
 return leg(w.clip(0))-leg((-w).clip(0))
def byyear(data,y):return [r for r in data if r['y']==y]
def fitall(data,title,book,annualPaths):
 years=[];monthly={k:[]for k in ('third','neutral')};count=0
 for y in range(2014,2025):
  a=byyear(data,y);f=vector(a,'factor');X=controls(a);v=rank(a,'low');money=rank(a,'cashYield');gross=rank(a,'gross')
  w=neutral(v,X);t0=thirds(a,'low')
  inds=X[:,:-5];r=dict(year=y+1,n=len(a),exits=sum(i['exit']for i in a),exposure=max(abs(w@X)),maxweight=max(abs(w)),eff=2/(w@w),size=X.shape[1],rawExposure=max(abs(scale(v)@X)))
  weights=dict(third=t0,thirdN=neutral(t0,X),linear=scale(v),industry=neutral(v,inds),neutral=w,
   exValue=neutral(v,np.delete(X,-2,axis=1)),cashNet=neutral(money,np.column_stack([X,gross])),debtNet=neutral(gross,np.column_stack([X,money])),
   grossN=neutral(gross,X),plainN=neutral(rank(a,'plain'),X),salesN=neutral(rank(a,'grossSales'),X),
   plain=thirds(a,'plain'),cashYield=thirds(a,'cashYield'),gross=thirds(a,'gross'),cheap=thirds(a,'cheap'))
  if title not in ('prior','explicit'):
   for k in ('debtAssets','netAssets'):
    weights[k]=thirds(a,k);weights[k+'N']=neutral(rank(a,k),X)
  for k,g in weights.items():r[k]=g@f*C
  r.update(active=(t0.clip(0)@f-f.mean())*C,long=t0.clip(0)@f*C-1,short=(-t0).clip(0)@f*C-1,eligible=f.mean()*C-1)
  exits=vector(a,'exit')
  r.update(exitsZero=w@np.where(exits,0.,f)*C,exitHair=w@(f*np.where(exits,.75,1.))*C,
    adverse=w@(f*np.where(exits,1-.25*np.sign(w),1.))*C,clipped=w@np.minimum(f,2.)*C)
  if title=='prior':
   picks=[q for i,q in enumerate(a)if t0[i]>0];ret=vector(picks,'factor')
   for k in ['health','marginGap','exDebt','lowDebt']:
    r['inner'+k]=(thirds(picks,k).clip(0)@ret-ret.mean())*C
  for i,q in enumerate(a):
   book.append({k:q.get(k)for k in ['y','ticker','label','cik','key','id','low','cap','m','g','mom','industry','value','cash','debt','net','assets','factor','exit','stop','scope','split']}|dict(sample=title,w=w[i],tercile=t0[i]))
  use=[q for q in a if q['monthly']!=None];count+=len(use)
  if len(use)==len(a):m,n=t0,w
  else:m,n=thirds(use,'low'),neutral(rank(use,'low'),controls(use))
  for k,g in zip(monthly,[m,n]):monthly[k].extend(drift(use,g))
  years.append(r)
 annualPaths[title]=monthly
 return dict(n=len(data),names=len(set(q['cik']for q in data)),monthly=count,exits=sum(x['exits']for x in years),maxError=max(x['exposure']for x in years),annual=years,stats={k:summary(vector(years,k))for k in years[0] if k not in ('year','size','exits','n')})
def simple(a,k):
 rows=[]
 for y in range(2014,2025):
  b=byyear(a,y);f=vector(b,'factor');w=thirds(b,k)
  rows.append(dict(year=y+1,n=len(b),spread=w@f*C,active=(w.clip(0)@f-f.mean())*C,long=w.clip(0)@f*C-1,eligible=f.mean()*C-1))
 return dict(n=len(a),annual=rows,stats={k:summary(vector(rows,k))for k in ('spread','active','long','eligible')},cagr=math.prod(1+x['long']for x in rows)**(1/11)-1)
def regimes():
 if not Path("api/BAA10YM.json").exists():return read("regime_flags")
 d={}
 for s in ('GS10','BAA10YM','USREC'):
  v=[r['value']for r in read('api/'+s)['observations']];assert len(v)==133
  d[s]=[i+2015 for i in range(11)if (max(v[12*i+1:12*i+13])>0 if s=='USREC'else v[12*i+12]>v[12*i])]
 save("regime_flags",d)
 return d
def run():
 o,b,l=panels();save('ledger',l);a=[x|dict(key=x['ticker']) for x in l if 'assetSignal'in x]
 full=[r for r in b if r['full']];p=[r for r in o if r['mom']!=None]
 book=[];paths={}
 d=dict(coverage=Counter(x['reason']for x in l),regimes=regimes(),old=simple(o,'low'),market=simple(b,'low'),asset=simple(a,'assetSignal'),assetNet=simple(a,'netAssetSignal'))
 assert np.allclose(vector(d['old']['annual'],'spread'),read('benchmark'),rtol=0,atol=1.e-10)
 for name,rows in [('prior',p),('broad',full),('outside',[r for r in full if r['fresh']]),('families',[r for r in full if r['fresh'] and r['label'] not in {z['ticker'] for z in o}]),('strict',[r for r in full if r['strict']]),('noUtilities',[r for r in full if r['industry']!='49']),('explicit',[r for r in p if not r['implicit']])]:
  d[name]=fitall(rows,name,book,paths)
  print(name,len(rows),'exits',d[name]['exits'],'monthly',d[name]['monthly'],[(k,round(v['avg']*100,2))for k,v in d[name]['stats'].items()if k in ['third','linear','industry','neutral','grossN','cashNet','debtNet','debtAssetsN','netAssetsN','adverse','active','innerhealth','innermarginGap','innerexDebt']])
 save('weights',book);save('results',d);save('paths',paths)
 if '--factors' in sys.argv:
  ff=factors()
  out={n:{k:fit(np.array(v),ff) for k,v in q.items()}for n,q in paths.items()}
  save('factor_fit',out);print(out['broad'])
 print(d['coverage'],d['regimes'])
if __name__=='__main__':run()
