import numpy as np
from scipy.stats import rankdata,t

def stats(x):
    a=np.asarray(x,float)
    n=len(a)
    if not n:return dict(n=0)
    out=dict(n=n,avg=float(a.mean()),wins=int(sum(a>0)))
    if n>1:
        se=a.std(ddof=1)/np.sqrt(n)
        d=t.ppf(.975,n-1)*se
        out.update(lo=out['avg']-d,hi=out['avg']+d,lower99=out['avg']-t.ppf(.99,n-1)*se)
    return out

def weights(a,key):
    w=rankdata([r[key] for r in a])-(len(a)+1)/2
    assert w.max()>0
    return w/w.clip(0).sum()

def spread(w,f,c=.001):
    return w@f-c*(2+abs(w)@f)

