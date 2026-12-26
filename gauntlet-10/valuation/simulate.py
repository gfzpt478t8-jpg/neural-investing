from inputs import get,save
from peers import panel,Peers
import numpy as np
from datetime import date
from kernel import value,premium
import tiny,sys
def shrunk(z,base,n=25,frequency=False):
    a=z[np.isfinite(z)]
    return (len(a)*(np.mean(a) if frequency else np.median(a))+n*base)/(len(a)+n)if len(a)else base
def economic(train,capital):
    # Prefer changes in reported operating capital. Disallow small denominators.
    def ic(k):return capital.get(k,{}).get('ic') or np.nan
    a,b=np.array([(ic(r['id']),ic(r['outcome'])) for r in train]).T
    s,m,G,M=np.array([[r[k]for k in ('s','m','G','M')]for r in train]).T
    sales=s*(1+G)**3;before=.77*s*m;after=.77*sales*M
    with np.errstate(divide='ignore',invalid='ignore'):
        ok=(a>s*.05)&(b>sales*.05)
        add=ok&(b-a>.06*a)
        r=np.where(add,(after-before)/(b-a),np.nan)
        k=np.where(add&(sales>1.03*s),(b-a)/(sales-s),np.nan)
        persistence=np.where(ok&(before/a>.10),(after/b>.10).astype(float),np.nan)
    return np.column_stack([np.clip(r,.04,.35),np.clip(k,.15,3.),persistence,np.clip(m,-.25,.55)])
def make(rows,model,cap,betas,rf):
    _,paths,local=model.draws(rows)
    econ=economic(model.train,cap)
    fallback=[shrunk(col,default,50,j==2)for j,(col,default) in enumerate(zip(econ.T,[.10,2/3,.5,.12]))]
    priors={s:[shrunk(col,b,25,j==2)for j,(col,b) in enumerate(zip(econ[model.secs==s].T,fallback))] for s in set(r['industry']for r in rows)}
    rate,cost,stay,base=np.array([priors[r['industry']]for r in rows]).T[:,:,None]
    ev,m,age,beta=np.array([[r['ev']/r['s'],r['m'],(date(r['y'],12,20)-date.fromisoformat(r['end'])).days/365.25,betas[str(r['industry'])]]for r in rows]).T[:,:,None]
    w=rf+.055*beta
    assert w.min()>=.04 and w.max()<=.15
    anchor=.5*(m+base)
    g=np.clip((paths[:,:,0]+.05)*.5,-.20,.30)
    M=np.clip((paths[:,:,1]+anchor)*.5,-.6,.65)
    a,b,p,_=econ[model.indices].transpose(2,0,1)
    roi=np.where(np.isfinite(a),.5*(rate+a),rate)
    k=np.where(np.isfinite(b),.5*(cost+b),cost)
    duration=3+9*np.where(np.isfinite(p),.5*(stay+p),stay)
    exact=value(m,g,M,k,roi,w,duration,age)
    approx=value(m,g,M,k,roi,w,duration,age,tiny.approx)
    score=dict(noExcess=value(m,g,M,k,w,w,duration,age),model=exact,net=approx,flat=value(m,.05,m,cost,rate,w,3+9*stay,age),
       mean=value(m,.05,anchor,cost,rate,w,3+9*stay,age),uniform=value(m,g,M,k,roi,rf+.055,duration,age),
       dated=value(m,g,M,k,roi,w,duration,0))
    def bands(v):return np.quantile(v,[.1,.5,.9],axis=1).T
    G,T,K,V=map(bands,(g,M,k,exact/ev))
    for i,r in enumerate(rows):
        assert local[i]==r['local'] and abs(np.median(paths[i,:,0])-r['G'])<1e-8
        r.update(g10=G[i].tolist(),m10=T[i].tolist(),k10=K[i].tolist(),v10=V[i].tolist(),
            revert=anchor[i,0],discount=w[i,0],ronic=rate[i,0],years=3+9*stay[i,0],observed=int(np.isfinite(b[i]).sum()),
            **{j:np.median(v[i])/ev[i,0] for j,v in score.items()})
    return np.column_stack([z.ravel() for z in np.broadcast_arrays(m,g,M,k,roi,w,duration,age)]),abs(exact-approx).ravel(),dict(n=len(model.train),known=max(r['known']for r in model.train),roi=np.isfinite(econ[:,0]).sum(),capital=np.isfinite(econ[:,1]).sum(),persistence=np.isfinite(econ[:,2]).sum())
def run():
    data=get('audit.json.gz');cap=get('capital/data.json.gz')
    blocked=set(get('identity/blocked.json')['all'])
    assert all(r['cik']in blocked for r in data)
    train=[r for r in panel()[0]if r['cik']not in blocked]
    tiny.load();xs=[];es=[];hist={}
    for y in range(2014,2025):
        a=[r for r in data if r['y']==y]
        p=Peers(train,y)
        x,e,hist[y]=make(a,p,cap,get('discount/betas.json')[str(y)],get('feeds.json')[str(y)]['rate'])
        xs.append(x);es.extend(e)
    save('scored.json.gz',data)
    save('simulation.json',dict(history=hist,synthetic=tiny.validate(),n=len(es),p95=np.quantile(es,.95),mae=np.mean(es),maximum=max(es)))
    np.save('scenario.npy',np.vstack(xs))
    print(hist[2024],np.quantile(es,[.5,.95,1]))
if __name__=='__main__':run()
