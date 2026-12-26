from study import ROOT, get, np, contributions, tails, pnl
from payoff import forecast
from horizon import follow
from itertools import groupby

def test():
    assert np.isclose(pnl(np.array([1.,-1.]),np.ones(2)),-.004)
    assert np.allclose(tails(np.arange(100),1)[[0,-1]],[-1,1])
    assert np.allclose(contributions(np.array([int(m&1) for m in range(128)])),[1,0,0,0,0,0,0])
    x=dict(cik='a',y=2014,exit=False,factor=1.2)
    assert follow(x,{})==(1.2,'missing') and follow(dict(x,exit=True),{})==(1.2,'exit')
    data=[r for r in get(ROOT/'audit.json.gz') if not r['virgin']]
    groups={y:list(a) for y,a in groupby(sorted(data,key=lambda r:r['y']),key=lambda r:r['y'])}
    study=get('study.json')
    for s in study['annual']:
        rows=groups[s['year']-1]
        for rule,key in [('gap','engine'),('naive','simple')]:
            ranked=sorted(rows,key=lambda r:(r[rule],r['cik']))
            for pct in [1,5,10,20]:
                k=(len(rows)*pct+99)//100
                long=sum(r['factor'] for r in ranked[-k:])/k
                short=sum(r['factor'] for r in ranked[:k])/k
                assert abs(.999*long-1.001*short-.002-s['tails']['direct'+str(pct)][key])<1e-9
                assert s['tails']['hedged'+str(pct)]['exposure']<1e-8
        assert np.allclose(np.sum(s['effects'],axis=0)+s['raw'],s['full'])
    for a in get('payoff.json')['annual']:
        y=a['year']-1
        hist=[v for k,v in groups.items() if k<y-1]
        assert sum(map(len,hist))==a['trainN']
        for key in ['gap','naive']:
            assert np.array_equal(forecast(hist,groups[y],key),
                                  forecast(hist,[{key:r[key]} for r in groups[y]],key))
    for a in get('horizon.json')['cohorts']:
        assert a['pairedLow']<=a['paired']<=a['pairedHigh']
    assert len(get('breakdown.json')['gap']['annual'])==11
    print('PASS: costs, selection, exposures, attribution, forecast isolation and horizon checks')

if __name__=='__main__':
    test()
