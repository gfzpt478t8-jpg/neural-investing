"""Offline G10. Run python3 restore.py 09 from repository root first."""
import sys
from pathlib import Path
from math import comb,ceil
import numpy as np
from scipy.stats import rankdata,t
ROOT=Path(__file__).resolve().parent.parent/'gauntlet-09'
sys.path.insert(0,str(ROOT))
from test09 import arrays,res,styles
from economics import stats
from inputs import get,save

def pnl(w,f,cost=.001):
    return w@f-cost*(2+abs(w)@f)

def tails(score,pct):
    n=len(score)
    k=ceil(n*pct/100)
    order=np.argsort(score,kind='stable')
    w=np.zeros(n)
    w[order[:k]]=-1/k
    w[order[-k:]]=1/k
    return w

def ic(w,f):
    return np.corrcoef(rankdata(np.round(w,10)),rankdata(f))[0,1]

def contributions(v):
    # Exact Shapley average over all control orders, grouping industry.
    return np.array([sum((v[m|1<<j]-v[m])/(7*comb(6,m.bit_count()))
                         for m in range(128) if not m&(1<<j)) for j in range(7)])

def trial(a):
    rank,industry,z=arrays(a)
    f=np.array([r['factor'] for r in a])
    X=np.column_stack([industry,z])
    scores=[rank(s) for s in ('gap','naive')]
    full,base=[res(s,X) for s in scores]
    assert np.allclose(full,[r['weight'] for r in a],atol=1e-10,rtol=0)
    assert np.allclose(base,[r['baseWeight'] for r in a],atol=1e-10,rtol=0)
    values=[]
    for mask in range(128):
        cols=[j for j in range(6) if mask&(2<<j)]
        controls=np.column_stack([industry if mask&1 else np.ones(len(a)),z[:,cols]])
        w=res(scores[0],controls)
        values.append([ic(w,f),pnl(w,f)])
    v=np.array(values)
    changes=contributions(v)
    assert np.allclose(changes.sum(0),v[-1]-v[0])
    out={}
    for pct in (1,5,10,20):
        # Signal extremes proxy conviction. Rehedge across the whole universe.
        raw=[tails(s,pct) for s in scores]
        for mode,legs in [('direct',raw),('industry',[res(w,industry) for w in raw]),('hedged',[res(w,X) for w in raw])]:
            w,b=legs
            assert np.isclose(abs(w).sum(),2) and abs(w.sum())<1e-8
            out[f'{mode}{pct}']=dict(namesPerSide=np.count_nonzero(raw[0])//2,
                retained=abs(w[raw[0]!=0]).sum()/2,peak=max(abs(w)),
                engine=pnl(w,f),simple=pnl(b,f),stress=pnl(w,f,.003),
                adverse=pnl(w,f*(1-.25*np.sign(w)*np.array([r['exit'] for r in a]))),
                exposure=max(abs(w@X)))
    return dict(year=a[0]['y']+1,n=len(a),raw=v[0].tolist(),industry=v[1].tolist(),
                full=v[-1].tolist(),simple=pnl(base,f),effects=changes.tolist(),tails=out)

def summarize(rows):
    result={}
    for key in rows[0]['tails']:
        a=[r['tails'][key] for r in rows]
        x=np.array([r['engine'] for r in a])
        delta=x-[r['simple'] for r in a]
        def lower(d):
            return d.mean()-t.ppf(1-.05/24,len(d)-1)*d.std(ddof=1)/np.sqrt(len(d))
        result[key]=dict(engine=stats(x),simple=stats(x-delta),difference=stats(delta),
            simultaneousLower=[lower(x),lower(delta)],exBest=np.sort(x)[:-1].mean(),
            stress=np.mean([r['stress'] for r in a]),adverse=np.mean([r['adverse'] for r in a]),
            retained=np.mean([r['retained'] for r in a]),peak=max(r['peak'] for r in a))
    return result

if __name__=='__main__':
    data=[r for r in get(ROOT/'audit.json.gz') if not r['virgin']]
    rows=[trial(sorted([r for r in data if r['y']==y],key=lambda r:r['cik'])) for y in range(2014,2025)]
    assert sum(r['n'] for r in rows)==1485
    assert np.allclose([r['full'][1] for r in rows],[r['charges'] for r in get(ROOT/'checks.json')['primary']['annual']])
    out=summarize(rows)
    effects={name:[stats(x) for x in np.array([r['effects'][i] for r in rows]).T]
             for i,name in enumerate(['industry']+styles)}
    save('study.json',dict(annual=rows,controls=effects,selection=out))
    for k in ['raw','industry','full','simple']:
        print(k,np.mean([r[k] for r in rows],axis=0))
    for k,v in effects.items():print(k,*[round(x['avg'],5) for x in v])
    for k,v in out.items():print(k,*[round(v[j]['avg'],4) for j in ('engine','simple','difference')],v['engine']['wins'],round(v['exBest'],4),round(v['retained'],3))
