from signals import build,load
from statistics import mean
import numpy as np
from scipy.stats import rankdata
import json

controls=['momentum','value','reversal','margin']
def spread(w,f,c=.001):
    return float(w@f-c*(2+abs(w)@f))

def calc(rows,k='selling',target='factor',neutral=False):
    a=[r for r in rows if target in r and (not neutral or all(r.get(j)!=None for j in controls))]
    if len(a)<8:return dict(n=len(a))
    def rank(col):return rankdata([r[col] for r in a])-(len(a)+1)/2
    w=rank(k)
    if neutral:
        x=np.column_stack([np.ones(len(a))]+[rank(j) for j in controls])
        w-=x@np.linalg.lstsq(x,w,rcond=None)[0]
    if w.max()<1e-10:return dict(n=len(a))
    w/=w.clip(0).sum()
    assert abs(sum(w))<1e-9 and abs(sum(abs(w))-2)<1e-9
    if neutral:assert max(abs(w@x))<1e-8
    f=np.array([r[target] for r in a])
    return dict(n=len(a),net=spread(w,f),stress=spread(w,f,.003),gross=float(w@f),peak=float(max(abs(w))),
                long=float(w.clip(0)@f-1),shortBasket=float((-w).clip(0)@f-1))

def evaluate(y):
    a,info=build(y)
    sets=dict(all=a,healthy=[r for r in a if r['healthy']],other=[r for r in a if r['healthy']==False],
              clean=[r for r in a if not r['forecast']],noSplits=[r for r in a if r['split']==1])
    out={}
    for name,b in sets.items():
        out[name]={}
        for key in ('selling','pressure','isolated','fraction'):
            match=[r for r in b if all(r.get(j)!=None for j in controls)]
            out[name][key]=dict(base=calc(b,key),matched=calc(match,key),controlled=calc(b,key,neutral=True))
        out[name]['controls']={j:calc(match,j) for j in controls}
    horizons=['h1','h3','h6','h12'] if y==2013 else ['dec']
    timing={h:{k:calc(a,k,h) for k in ('selling','pressure')} for h in horizons}
    return dict(coverage=info,tests=out,timing=timing,rows=a)

if __name__=='__main__':
    d={y:evaluate(y) for y in [2013,2026]}
    for k in ['selling','pressure']:
        d[k+'Passed']=all(d[y]['tests']['all'][k][variant].get('stress',0)>0 for y in (2013,2026) for variant in ('base','controlled'))
    with open('results.json','w') as f:json.dump(d,f,separators=(',',':'),allow_nan=False)
