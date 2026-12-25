"""Chronological distillation of simulated value distributions. Requires NumPy and SciPy."""
import os
for var in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[var]='1'
from pathlib import Path
import json
from time import perf_counter_ns
from statistics import median
import numpy as np
from scipy.optimize import minimize

HERE=Path(__file__).resolve().parent
SEED=4927
PROBS=np.arange(1,64)/64
WIDTH=16
FEATURES=['current margin','growth center','margin center','log turnover','half-life','WACC','terminal ROIC','growth sigma','margin sigma','log turnover sigma']

def squash(x):
    return x/(2+x)

def center(x):
    """Single deterministic path from the economic features. No simulated outcomes."""
    m,g,mt,lt,h,w,r=x[:,:7].T
    s=np.ones(len(x))
    ev=np.zeros_like(s)
    turn=np.exp(lt)
    for i in range(1,11):
        rate=g if i<=3 else .025+(g-.025)*2**(-(i-3)/h)
        ds=s*rate
        s=s+ds
        op=s*(m+(mt-m)*min(i/3,1))
        ev+=(op-.23*op.clip(0)-ds.clip(0)/turn)/(1+w)**i
    ev+=s*1.025*np.maximum(mt,0)*.77*(1-.025/r)/(w-.025)/(1+w)**10
    return squash(ev.clip(.001))[:,None]

def acc_network(x,y,lam):
    rng=np.random.default_rng(SEED)
    k,n=x.shape[1],y.shape[1]
    shapes=[(k,WIDTH),(1,WIDTH),(WIDTH,n),(k,n),(1,n)]
    split=np.cumsum([a*b for a,b in shapes])[:-1]
    def unpack(v):return [a.reshape(s)for a,s in zip(np.split(v,split),shapes)]
    def pack(vals):return np.concatenate([a.ravel()for a in vals])
    init=[rng.normal(size=s)*sd for s,sd in zip(shapes,[.35,.2,.1,0.,0.])]
    def loss(v):
        w,b,z,skip,j=unpack(v)
        h=np.tanh(x@w+b)
        d=h@z+x@skip+j-y
        e=(d@z.T)*(1-h*h)
        grad=pack([x.T@e,e.sum(0),h.T@d,x.T@d,d.sum(0)])
        return .5*((d*d).sum()+lam*v@v),grad+lam*v
    sol=minimize(loss,pack(init),jac=True,method='L-BFGS-B',options={'maxiter':600,'ftol':1e-10})
    return unpack(sol.x),sol.nit

def fit(x,y,kind,use_offset,lam):
    off=center(x) if use_offset else np.zeros((len(x),1))
    xx=np.column_stack((x,off)) if use_offset else x
    mean=xx.mean(0)
    sd=xx.std(0).clip(1e-6)
    xx=((xx-mean)/sd).clip(-5,5)
    yy=y-off
    baseline=yy.mean(0)
    yy-=baseline
    basis=np.linalg.svd(yy,full_matrices=False)[2][:6]
    scale=np.sqrt(np.mean(np.sum(yy**2,axis=1))).clip(1e-6)
    target=yy@basis.T/scale
    if kind=='ridge':
        params=[np.linalg.solve(xx.T@xx+lam*np.eye(xx.shape[1]),xx.T@target)]
        nit=1
    else:
        params,nit=acc_network(xx,target,lam)
    def predict(x):
        off=center(x) if use_offset else 0
        xx=np.column_stack((x,off)) if use_offset else x
        xx=((xx-mean)/sd).clip(-5,5)
        if kind=='ridge': y=xx@params[0]
        else:
            w,b,z,skip,j=params
            y=np.tanh(xx@w+b)@z+xx@skip+j
        return np.sort((off+baseline+scale*y@basis).clip(squash(.001),1-1e-10),axis=1)
    return predict,sum(v.size for v in params),nit

def survival(q,spot):
    """Piecewise-linear CDF over bounded quantiles. Both tails saturate."""
    v=squash(spot)
    n=(q<=v[:,None]).sum(1)
    rows=np.arange(len(v))
    j=n.clip(1,len(PROBS)-1)
    a=q[rows,j-1];b=q[rows,j]
    f=PROBS[j-1]+((v-a)/(b-a).clip(1e-12)).clip(0,1)/64
    return np.where(n==0,1.,np.where(n==len(PROBS),0.,1-f))

def timing(fn):
    for _ in range(10):fn()
    samples=[]
    for _ in range(31):
        a=perf_counter_ns()
        for i in range(20):fn()
        samples.append((perf_counter_ns()-a)/20000)
    return dict(median_us=median(samples),p95_us=float(np.quantile(samples,.95)))

def main(path=HERE.parent/'paths.npz'):
    with np.load(path,allow_pickle=False)as data:
        x=data['features'].astype(float);y=data['year'].astype(int)
        spot=data['spot'].astype(float);group=data['group'].astype(int)
        key=data['key'].astype(str);issuer=data['issuer'].astype(str);logev=data['logEV'].astype(float)
    assert x.shape==(len(y),10) and logev.shape==(len(y),4096)
    assert np.isfinite(x).all() and np.isfinite(logev).all() and (spot>0).all()
    assert np.all(x[:,4]>0) and np.all(x[:,5:7]>.025)
    unique=np.zeros(len(y),bool)
    unique[np.unique(np.char.add(np.char.add(y.astype(str),'-'),issuer),return_index=True)[1]]=True
    tune=unique&(y<2021)
    val=unique&(y>=2021)&(y<=2022)
    train=tune|val
    test=(y>=2023)&(y<=2025)
    unique_test=test&unique
    assert all(mask.sum()>0 for mask in [tune,val,train,unique_test])
    q=squash(np.exp(np.quantile(logev[train],PROBS,axis=1).T))
    summary=dict(seed=SEED,train_cutoff=2022,fit=int(tune.sum()),validation=int(val.sum()),refit=int(train.sum()),
                 test=int(unique_test.sum()),positions=int(test.sum()),timing_unit='microseconds per batch of unique held-out issuer-years',
                 target='Simulated probability EV/sales exceeds spot. No stock returns used.',
                 split='2015–20 tuning fit, 2021–22 validation by transformed quantile MAE, 2015–22 final fit, 2023–25 test. First occurrence per issuer-year in fitting and pooled error. Panel-level overlap includes each panel separately.',
                 method='63 simulated EV/sales quantiles, v/(2+v) scale, six principal components fitted on training data, sorted output with linear CDF interpolation. Optional single center path uses only features. Ridge vs 16 tanh units with linear skip and L2, L-BFGS-B, up to 600 iterations.',
                 features=FEATURES)
    models={}
    for kind in ['ridge','neural']:
        def select(offset,lam):
            pred,*_=fit(x[tune],q[tune[train]],kind,offset,lam)
            return float(abs(pred(x[val])-q[val[train]]).mean()),offset,lam
        score,offset,lam=min(select(o,l) for l in [.01,.1,1.] for o in [False,True])
        pred,count,nit=fit(x[train],q,kind,offset,lam)
        models[kind]=pred
        summary[kind]=dict(center_offset=offset,l2=lam,validation_quantile_mae=score,parameters=count,iterations=nit)
    exact=(logev>np.log(spot)[:,None]).mean(axis=1)
    true_ratio=np.median(np.exp(logev),axis=1)/spot
    xt=x[unique_test];st=spot[unique_test]
    # Convert the matrix to disjoint sorted intervals, one per issuer.
    trials=logev[unique_test]
    low=min(trials.min(),np.log(st).min())
    high=max(trials.max(),np.log(st).max())
    offsets=np.arange(len(st))*(high-low+1.)
    packed=(np.sort(trials,axis=1)+offsets[:,None]).ravel()
    def exact_search():
        return 1+np.arange(len(st))-np.searchsorted(packed,np.log(st)+offsets,side='right')/4096
    assert np.array_equal(exact_search(),exact[unique_test])
    runtime={'cached':timing(exact_search),'batch':int(unique_test.sum()),'unit':summary.pop('timing_unit')}
    runtime['cached']['bytes']=int(packed.nbytes)
    runtime['direct']=timing(lambda:(trials>np.log(st)[:,None]).mean(1))
    for k,pred in models.items():
        values=np.zeros(len(y))
        test_q=pred(x[test])
        values[test]=survival(test_q,spot[test])
        predicted_ratio=np.zeros(len(y))
        predicted_ratio[test]=(2*test_q[:,31]/(1-test_q[:,31]))/spot[test]
        err=abs(values[unique_test]-exact[unique_test])
        assert np.isfinite(err).all()
        def rankings(indices,v,ratio):
            # Probability, median multiple, then historical key.
            return set(indices[np.lexsort((key[indices],-ratio[indices],-v[indices]))[:len(indices)//3]])
        total=hits=0
        by_panel=[]
        for g in [0,1]:
            for yr in [2023,2024,2025]:
                ids=np.where((y==yr)&(group==g))[0]
                a=rankings(ids,exact,true_ratio);b=rankings(ids,values,predicted_ratio)
                hits+=len(a&b);total+=len(a)
                by_panel.append(dict(group=g,year=yr,hits=len(a&b),n=len(a),mae=float(abs(exact[ids]-values[ids]).mean())))
        summary[k].update(mae=float(err.mean()),p95=float(np.quantile(err,.95)),overlap=hits/total,hits=hits,top=total,
                          panels=by_panel)
        precomputed=pred(xt)
        runtime[k]=timing(lambda:survival(pred(xt),st))
        runtime[k+'_cached']=timing(lambda:survival(precomputed,st))
        runtime[k+'_cached']['bytes']=int(precomputed.nbytes)
    m=summary['neural']
    summary['pass']=m['mae']<=.03 and m['p95']<=.08 and m['overlap']>=.90 and m['mae']<summary['ridge']['mae']
    return summary,runtime

if __name__=='__main__':
    result,runtime=main()
    (HERE/'timing.json').write_text(json.dumps(runtime,indent=2)+'\n')
    report=json.dumps(result,indent=2,allow_nan=False)
    (HERE/'summary.json').write_text(report+'\n')
    print(report)
