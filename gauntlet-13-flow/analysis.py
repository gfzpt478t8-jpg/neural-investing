from signals import dataset
import numpy as np
from scipy.stats import rankdata,t
import json

def weights(rows,key,neutral=True):
    def rank(k):return rankdata([r[k]for r in rows])-(len(rows)+1)/2
    w=rank(key)
    if neutral:
        sic=np.array([r['industry'] for r in rows])
        x=np.column_stack([*(sic==j for j in sorted(set(sic))),rank('value'),rank('mom'),rank('m')])
        w=w-x@np.linalg.lstsq(x,w,rcond=None)[0]
        if len(rows)-np.linalg.matrix_rank(x)<5:return None
    if max(w)<1e-8:return None
    w=w/w.clip(0).sum()
    assert abs(sum(w))<1e-9 and np.isclose(abs(w).sum(),2)
    if neutral:assert max(abs(w@x))<1e-7
    return w

def pnl(w,f,c=.001):
    return float(w@f-c*(2+abs(w)@f))

def stats(x,ci=True):
    if not x:return dict(n=0)
    out=dict(n=len(x),mean=float(np.mean(x)),wins=sum(v>0 for v in x))
    if ci and len(x)>1:
        half=float(t.ppf(.975,len(x)-1)*np.std(x,ddof=1)/np.sqrt(len(x)))
        out.update(lo=out['mean']-half,hi=out['mean']+half)
    return out

def run(panel,key,months):
    annual=[]
    for y,ls in panel.items():
        a=[r for r in ls if r['f'+str(months)] is not None and key in r
           and (key not in ('active','index') or ('active'in r and 'index'in r))]
        if len(a)<8:continue
        w=weights(a,key)
        if w is None:continue
        raw=weights(a,key,False)
        mom=weights(a,'mom',False)
        f=np.array([r['f'+str(months)] for r in a])
        ex=np.array([r['exit24'] if months==24 else r['indexExit'] and r['stop'][:7]<=f'{y+1}-{months:02d}' for r in a])
        base=pnl(w,f)
        annual.append(dict(y=y,n=len(a),managers=len(set(c for r in a for c in r['eligible'].get(key,r['voters']))),
               net=base,raw=pnl(raw,f),momentum=pnl(mom,f),increment=base-pnl(mom,f),
               stress=pnl(w,f,.003)-.01*months/12,
               adverse=pnl(w,f*(1-.25*ex*np.sign(w))),peak=float(max(abs(w)))))
    summary={k:stats([r[k]for r in annual],months!=24) for k in ('net','raw','momentum','increment','stress','adverse')}
    summary['late']=stats([r['net'] for r in annual if r['y']>=2021],False)
    return dict(annual=annual,summary=summary)

if __name__=='__main__':
    data=dataset()
    result={k:{str(m):run(data,k,m) for m in (1,3,6,12,24)}
            for k in ('net','new','add','trim','exit','active','index','others','bothProviders')}
    for k,v in result.items():
        print(k,[(m,s['summary']['net']['n'],round(s['summary']['net'].get('mean',0)*100,2)) for m,s in v.items()])
    a=result['net']['12']
    s=a['summary']
    result['pass']=min(r['managers']for r in a['annual'])>=50 and min(s['net']['lo'],s['increment']['lo'],
        s['stress']['mean'],s['adverse']['mean'],s['late']['mean'])>0
    print(s)
    json.dump(result,open('results.json','w'),allow_nan=False,sort_keys=True,separators=(',',':'))
