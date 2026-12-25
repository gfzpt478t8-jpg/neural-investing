"""Recompute annual spreads from ranked security-level records and exercise failure cases."""
from peers import *
from market import compare,valuation,order
from statistics import median,mean
def verify():
    rows=read('securities');res=read('market');universe=read('extra/positions')
    assert all(r['factor']>0 for r in universe)
    assert len({(r['year'],r['cusip'])for r in universe})==250
    assert len({(r['year'],r['cik'])for r in rows})==res['unique']
    assert len(res['excluded'])+res['results']['berkshire']['rows']==280
    assert all(r['filed']<=str(r['y'])+'-12-20'and r['date']<=str(r['y'])+'-12-20' for r in rows)
    for r in rows:
        t=valuation(r['m'],r['gHat'],r['need'],1.5,3,r['w'],.1)
        assert abs(t-r['ev']/r['s'])<1e-7
        assert r['lower']>=r['score']>=r['higher']
    for group,d in res['results'].items():
        sub=[r for r in rows if r['group']==group]
        assert len(d['annual'])==11 and not d['missed']
        for a in d['annual']:
            ls=[r for r in sub if r['year']==a['year']]
            n=len(ls)//3
            for key in ['score','quality','pool','macro','flat','lower','higher','adjust']:
                q=sorted(ls,key=lambda r:(-r[key],-r.get(key+'Tie',0),r['key']))
                spread=sum((hi['factor']-lo['factor'])*.999/1.001/n for hi,lo in zip(q[:n],q[-n:]))
                assert abs(a[key]-spread)<1e-10
        copy=[x.copy() for x in ls]
        copy[0]['factor']=None
        assert len(compare(copy)['annual'])==0
        if group!='berkshire':
            g05=read('baseline/'+group)['annual']
            assert all(abs(q['old']-orig['spread'])<1.e-10 for q,orig in zip(d['annual'],g05))
    base=read('calibration');details=json.loads(gzip.decompress(Path('forecasts.json.gz').read_bytes()))
    assert len(details)==base['margin']['n']
    seen=[r for r in details if r['M']!=None]
    for k in ('sic','pool','curve'):
        passed=[r[k]['m'][0]<=r['M']<=r[k]['m'][2]for r in seen]
        assert abs(mean(passed)-base['margin'][k]['hit'])<1e-10
        assert abs(median(abs(r['M']-r[k]['m'][1])for r in seen)-base['margin'][k]['error'])<1e-10
    for v in details:
        assert v['filed']<=str(v['y'])+'-09-30'
        if v['known']:assert v['known']<=str(v['y']+3)+'-09-30'
    print(len(rows),'DCF roots, 33 portfolio years, 264 spreads, three missing-payoff controls and',len(details),'forecast records verified')
if __name__=='__main__':verify()
