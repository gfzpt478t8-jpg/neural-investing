from statistics import mean
import json
import numpy as np
from panel import build
from flow import coverage,flows

from metrics import stats,weights,spread
from bridge import reconcile

def test(panel,key):
    rows=[]
    for y in range(2015,2026):
        a=[r for r in panel if r['y']==y and r[key] is not None]
        if len(a)<4 or len({r[key] for r in a})<2:continue
        w=weights(a,key)
        f=np.array([r['factor'] for r in a])
        exits=np.array([r['exits'] for r in a])
        s=spread(w,f)
        d=dict(year=y,n=len(a),net=s,stress=spread(w,f,.003),
               adverse=spread(w,f-.25*np.sign(w)*exits),
               long=.999*(w.clip(0)@f)-1.001,equal=.999*f.mean()-1.001)
        d['vsEqual']=d['long']-d['equal']
        for k in ('naive','value','mom','gap'):
            d[k]=spread(weights(a,k),f)
            d['vs'+k]=s-d[k]
        rows.append(d)
    if not rows:return dict(annual=[],summary={})
    summary={k:stats([r[k] for r in rows]) for k in rows[0] if k not in ('year','n')}
    summary['late']=stats([r['net'] for r in rows if r['year']>=2021])
    return dict(annual=rows,summary=summary)

def accuracy(panel,key):
    annual=[]
    for y in range(2015,2024):
        a=[r[key] for r in panel if r['y']==y and key in r]
        if a:
            annual.append(dict(y=y,n=len(a),**{k:mean(r[k] for r in a)
                          for k in ('error','simple','hit','below')}))
    return dict(annual=annual,summary={k:stats([r[k] for r in annual])
                        for k in ('error','simple','hit','below')})

def run():
    p=build()
    trials={k:test(p,k) for k in ('gap','growth','relative','discipline','flow','singleFlow','easy','hard')}
    trials['five']=test(build(5),'gap')
    s=trials['gap']['summary']
    gate=all(s[k]['lower99']>0 for k in ('net','vsnaive','vsvalue','vsmom','vsEqual'))
    omit={str(i):test([r for r in p if r['sic']!=i],'gap')['summary']['net']['avg']
          for i in sorted({r['sic'] for r in p})}
    result=dict(bridge=reconcile(),simpleBridge=reconcile('naive'),trials=trials,omit=omit,flowCoverage=coverage(flows()),
                forecasts={k:accuracy(p,k) for k in ('margin','sales')},
                passed=bool(gate and min(s[k]['avg'] for k in ('late','adverse'))>0))
    for name,obj in [('panel',p),('results',result)]:
        with open(name+'.json','w') as f:
            json.dump(obj,f,allow_nan=False,sort_keys=True,separators=(',',':'))
    for k,v in trials.items():print(k,v['summary'].get('net'))
    print('Gate',result['passed'])

if __name__=='__main__':run()
