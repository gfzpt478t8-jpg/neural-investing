import os
for k in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'): os.environ[k]='1'
from models import *
from cohort import cohort,features
import json,platform,scipy,subprocess
from pathlib import Path
from statistics import median
from math import ceil
def write(name,d):
    Path(name+'.json').write_text(json.dumps(d,indent=2,allow_nan=False,default=lambda x:x.tolist()))
def stats(y,ref):
    err=abs(y/ref-1)*100
    return dict(median_error_pct=np.median(err[:,1]),p95_error_pct=np.percentile(err,95,axis=0),max_error_pct=err.max(0))
def benchmark():
    panel,reject=cohort()
    assert len(panel)==100
    sales=np.array([[r[3] for r in a] for a in panel.values()],float)
    t=clock()
    exact=reference()
    setup=clock()-t
    methods,costs=train(exact)
    def run(method,shift=0.,rate=.1):
        x=features(sales,shift,rate)
        mult,count=methods[method](x)
        return mult*sales[:,-1:],count
    for m in methods:run(m)
    rng=np.random.default_rng(349)
    raw={k:[] for k in methods}
    for _ in range(11):
        for m in rng.permutation(list(methods)):
            t=clock()
            y,count=run(m)
            raw[m].append((clock()-t)*1000)
            assert y.shape==(100,3) and np.isfinite(y).all()
    med={m:median(raw[m]) for m in methods}
    speed={m:dict(median_ms=med[m],p95_ms=np.percentile(raw[m],95),speedup=med['A']/med[m],
            break_even_batches=ceil(1000*(costs['labels']+costs[m])/(med['A']-med[m])) if m!='A' and med[m]<med['A'] else None) for m in methods}
    cases={'base':(0.,.10),'rate_down':(0.,.09),'rate_up':(0.,.11),'growth_down':(-.02,.1),'growth_up':(.02,.1),'stress':(-.10,.14)}
    result={}; metrics={}
    for name,args in cases.items():
        x=features(sales,*args)
        result[name]={}; metrics[name]={}
        for m in methods:
            start=clock()
            y,count=run(m,*args)
            ms=(clock()-start)*1000
            result[name][m]=y
            score=stats(y,result[name]['A'])
            score.update(fallback=count,ood=int(outside(x).sum()),single_ms=ms)
            if name!='base':
                a=y[:,1]/result['base'][m][:,1]-1
                b=result[name]['A'][:,1]/result['base']['A'][:,1]-1
                score.update(p95_shock_pp=np.percentile(abs(a-b)*100,95),wrong_direction=int((a*b<=0).sum()))
            metrics[name][m]=score
    x=features(sales)
    assert not np.any((x[:,None,:]==GRID[None,:,:]).all(axis=2))
    seed=stats(reference(9013)(x)*sales[:,-1:],result['base']['A'])
    bad=np.array([[-.21,.1,.1],[.51,.1,.1],[.1,.03,.1],[.1,.23,.1],[.1,.1,.06],[.1,.1,.16]])
    unseen=rng.uniform(GRID.min(0),GRID.max(0),(150,3))
    probe={}
    for m,f in methods.items():
        y,count=f(bad)
        probe[m]=dict(ood_count=count,max_err_pct=100*abs(y/exact(bad)-1).max(),unseen=stats(f(unseen)[0],exact(unseen)))
    zero=exact(np.array([[.03,0.,.10]]))[0]
    control=.16*(sum((np.exp(.03)/1.1)**t for t in range(1,6))+(np.exp(.03)/1.1)**5*1.025/.075)
    assert np.allclose(zero,control,rtol=1.e-12)
    assert stats(y*1.1,y)['median_error_pct']>1.
    info=dict(python=platform.python_version(),scipy=scipy.__version__,numpy=np.__version__,compiler=subprocess.getoutput('g++ --version').splitlines()[0],
              cpu=next(a for a in Path('/proc/cpuinfo').read_text().splitlines() if 'model name' in a))
    write('values',dict(tickers=list(panel),sales=sales,parameters=x,scenarios=cases,usd=result,excluded=reject))
    report=dict(info=info,setup_s=setup,offline_s=costs,timing=speed,trials_ms=raw,errors=metrics,probes=probe,independent_draws=seed,control=control)
    write('benchmark',report)
    print(speed,metrics['base'],seed)
if __name__=='__main__':benchmark()
