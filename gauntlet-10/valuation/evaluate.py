from inputs import get,save
from regress import factors,fit
from scipy.stats import rankdata,t
import numpy as np,sys
def stats(v):
 v=np.array(v,dtype=float);n=len(v)
 if not n:return None
 mean=v.mean();ci=t.ppf(.975,n-1)*v.std(ddof=1)/np.sqrt(n)if n>1 else None
 return dict(n=n,avg=mean,lo=mean-ci if n>1 else None,hi=mean+ci if n>1 else None,wins=int((v>0).sum()))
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
def run_group(rows,hedge=False,combined=False):
    annual=[];series={k:[] for k in ('model','flat','mean','gap','net')};e=0
    for y in range(2014,2025):
        a=[r for r in rows if r['y']==y]
        rank,ind,z=arrays(a);X=np.column_stack([ind,z])
        ret=np.array([r['factor']for r in a]);ex=np.array([r['exit']for r in a])
        row=dict(year=y+1,n=len(a),exits=ex.sum());weights={}
        use=np.array([r['virgin'] or not hedge for r in a])
        for k in ('model','net','flat','mean','gap','uniform','dated','naive','noExcess'):
            v=np.zeros(len(a));v[use]=(rankdata([r[k]for r in a if r['virgin']or not hedge])-(sum(use)+1)/2)/sum(use)
            w=res(v,X);weights[k]=w
            row[k]=w@ret*C
            if k in series:series[k].extend(path(a,w))
            e=max(e,max(abs(w@X)))
        w=weights['model'];u=weights['net']
        row.update(share=abs(w[use]).sum()/2,adverse=w@(ret*np.where(ex,1-.25*np.sign(w),1))*C,
            charged=w@ret-.001*(2+abs(w)@ret),deltaNet=row['net']-row['model'],turn=abs(w-u).sum()/2,
            vsMean=row['model']-row['mean'],vsFlat=row['model']-row['flat'],vs09=row['model']-row['gap'],vsSimple=row['model']-row['naive'])
        for i,r in enumerate(a):
            r['hedgeWeight'if hedge else 'combinedWeight' if combined else 'weight10']=w[i]
        annual.append(row)
    result={k:stats([r[k]for r in annual]) for k in annual[0] if k not in ('year','n','exits')}
    return dict(n=len(rows),exposure=e,annual=annual,stats=result,drop=min((sum(x['model']for x in annual)-r['model'])/10 for r in annual),monthly=series)
def econ(rows):
    a=[r for r in rows if r['y']<=2022];ls=[r for r in a if r['realM']!=None];iv=get('actual.json.gz')
    for r in ls:
        x,b=[iv.get(r[k],{}).get('ic')for k in ('annual','outcome')]
        r['realK']=(b-x)/(r['s']*((1+r['realG'])**3-1)) if x!=None and b!=None and (1+r['realG'])**3>1.03 else None
    years=[]
    for y in range(2014,2023):
        q=[r for r in ls if r['y']==y]
        def vec(k):return np.array([r[k]for r in q])
        g=vec('realG');m=vec('realM')
        row=dict(y=y,n=len(q),fixed=abs(g-.05).mean(),carry=abs(m-vec('m')).mean(),revert=abs(m-vec('revert')).mean(),priorG=abs(g-vec('G')).mean(),priorM=abs(m-vec('M')).mean())
        for n,tgt in [('g',g),('m',m)]:
            lo,mid,hi=vec(n+'10').T
            row[n]=abs(mid-tgt).mean();row[n+'Band']=np.mean((lo<=tgt)&(tgt<=hi));row[n+'Bias']=(mid-tgt).mean()
        row.update(gainG=row['fixed']-row['g'],gainM=row['revert']-row['m'])
        years.append(row)
    c=[r for r in ls if r['realK']!=None];k=np.array([r['realK']for r in c]);lo,mid,hi=np.array([r['k10']for r in c]).T
    return dict(n=len(ls),due=len(a),stats={k:stats([r[k]for r in years]) for k in years[0]if k not in ('y','n')},annual=years,capital=dict(n=len(k),hit=np.mean((lo<=k)&(k<=hi)),median=np.median(k),prediction=np.median(mid),mae=abs(k-mid).mean(),base=abs(k-2/3).mean()))
def run():
    data=get('scored.json.gz');a=[r for r in data if not r['virgin']];x=[r for r in data if r['virgin']]
    d={};f={}
    for k,b in [('combined',data),('hedge',data),('main',a)]:
        o=run_group(b,k=='hedge',k=='combined');o['econ']=econ(x if k=='hedge' else b)
        if '--factors' in sys.argv:f[k]={t:fit(np.array(v),factors())for t,v in o['monthly'].items()}
        d[k]=o;print(k,{n:round(v['avg']*100,3)for n,v in o['stats'].items()})
    if f:save('fits.json',f)
    save('results.json',d);save('evaluated.json.gz',data)
if __name__=='__main__':run()
