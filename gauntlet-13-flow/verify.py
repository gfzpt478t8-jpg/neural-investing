from signals import dataset, classify
from analysis import stats,pnl,weights
from match import read
import numpy as np
from statistics import mean
import json

def verify():
    years=dataset()
    result=read('results.json')
    panel=read('panel.json.gz')
    timing=read('timing.json')
    assert classify(100,200,2)=='flat' and classify(100,200,1)=='add'
    assert classify(50,201,4)=='add' and classify(50,199,4)=='trim'
    assert abs(pnl(np.array([1.,-1.]),np.ones(2))+.004)<1e-10
    counts=set()
    direct=set()
    signs={}
    votes={}
    for y,a in years.items():
        d=panel[str(y)]
        yearset=set()
        for row in d['rows']:
            z=next(r for r in a if r['cik']==row['cik'])
            assert abs(row['p2']/z['q2']/z['split']-1)<=.006
            assert abs(row['p3']/z['q3']-1)<=.006
            vals={c:int(np.sign(b-z['split']*p)) for c,(p,b) in row['shares'].items()}
            assert abs(mean(vals.values())-z['net'])<1e-10
            signs[y,z['cik']]=vals
            counts.update(vals)
            yearset.update(vals)
            if y==2014:direct.update(z['eligible'].get('bothProviders',[]))
            assert isinstance(z['indexExit'],bool)
        votes[y]=len(yearset)
        assert votes[y]>=50
        w=weights(a,'net')
        assert abs(sum(v*(r['f12']-1)-abs(v)*.001*(1+r['f12']) for r,v in zip(a,w))-
                   result['net']['12']['annual'][y-2014]['net'])<1e-10
    def drop(omit):
        returns=[]
        for y,a in years.items():
            b=[dict(r,test=mean(v for k,v in signs[y,r['cik']].items() if k not in omit)) for r in a]
            returns.append(pnl(weights(b,'test'),np.array([r['f12'] for r in b])))
        return mean(returns)
    assert len(direct)>=50 and len(votes)==11
    early={}
    for h in ('1','3','6','12','24'):
        perf=[]
        for y,a in years.items():
            b=[]
            for r in a:
                q=timing.get(f"{y}/{r['cik']}",{})
                if h in q:
                    assert q['entry']>q['latest']
                    b.append(dict(r,early=q[h]))
            if b:perf.append(pnl(weights(b,'net',False),np.array([r['early'] for r in b])))
        early[h]=stats(perf,h!='24')
    omit={c:drop({c}) for c in sorted(counts)}
    blackrock={c for d in panel.values() for c,v in d['managers'].items() if 'BLACKROCK' in v[0].upper()}
    out=dict(early=early,perYear=votes,unique=len(counts),paired2014=len(direct),
             noBlackrock=drop(blackrock),leaveOneOut=omit)
    print(len(counts),votes,early,min(omit.values()),max(omit.values()),out['noBlackrock'])
    json.dump(out,open('checks.json','w'),allow_nan=False,sort_keys=True)
if __name__=='__main__':verify()
