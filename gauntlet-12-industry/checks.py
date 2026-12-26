"""Reconcile date and position inputs and stress the institutional result."""
from vintage import get, assemble
from study import test
from statistics import mean
import json

def verify(y,report):
    recent=y=='2026'
    d=get('flows25' if recent else 'flows')
    rows=report['signals']
    quotes=get('quotes26' if recent else 'quotes14')
    ids={r['ticker'] for r in rows}
    assert len(ids)==len(rows)
    for t,pairs in d['shares'].items():
        assert [(b>a)-(b<a) if a+b else None for a,b in pairs]==d['scores']['2025' if recent else '2013'][t]
    for r in rows:
        q=quotes[r['ticker']]
        a,b=('2026-03','2026-11') if recent else ('2013-12-31','2014-12-31')
        assert abs(q[b][1]/q[a][1]-r['factor'])<1e-10
    for key,v in report['tests'].items():
        if not v: continue
        w=v['weights']
        assert abs(sum(w.values()))<1e-10 and abs(sum(map(abs,w.values()))-2)<1e-10
        for c,k in [(.001,'net'),(.003,'stress')]:
            total=sum(w.get(r['ticker'],0)*(r['factor']-1)-abs(w.get(r['ticker'],0))*c*(1+r['factor']) for r in rows)
            assert abs(total-v[k])<1e-10
    def trial(exclude):
        a=[]
        for r in rows:
            pairs=d['shares'].get(r['ticker'],[])
            signs=[(b>a)-(b<a) for i,(a,b) in enumerate(pairs) if i not in exclude and a+b]
            if len(signs)>=3:a.append(dict(r,flow=mean(signs)))
        return test(a,'flow')['net'] if len(a)>1 else None
    assert abs(trial(set())-report['tests']['flow']['net'])<1e-10
    omit={m:trial({i}) for i,m in enumerate(d['managers'])}
    subset=[r for r in rows if 'mom' not in r and 'flow' in r]
    common=[i for i,k in enumerate(d['managers']) if k not in set(get('flows')['managers'])&set(get('flows25')['managers'])]
    retained=[r for r in rows if sum(a+b>0 for a,b in d['shares'].get(r['ticker'],[])[3:])>=3]
    return dict(retainedN=len(retained),matchedFull=test(retained,'flow')['net'],omit=omit,sameManagers=trial(set(common)),missingMomentum=len(subset),
                noHistory=test(subset,'flow')['net'] if len(subset)>1 else None,
                omitVanguardStateStreetDimensional=trial({0,1,2}))

if __name__=='__main__':
    data=get('results')
    out={y:verify(y,r) for y,r in data.items()}
    for y,r in out.items():print(y,r)
    assert not any(all(r['pass'][k] for r in data.values()) for k in ('flow','naive','cycle'))
    extra,_,_=assemble(True,weighted=True)
    out['weightedSharesSensitivity']=test(extra,'naive')
    print('Weighted sensitivity',out['weightedSharesSensitivity']['n'],out['weightedSharesSensitivity']['net'])
    json.dump(out,open('checks.json','w'),allow_nan=False,sort_keys=True)
