"""Audit dated membership, tercile assignment, event counts and accounting data."""
import math
from collections import Counter
from source import *
from test import leverage
def main():
    rows=read('ranked');origins=read('origins');hist={x['id']:x for x in read('history')}
    facts={k:v for q in read('source').values() for k,v in q['rows'].items()}
    assert len(rows)==len(origins)==9809
    assert len({(v['y'],v['cik'])for v in rows})==9809
    assert set(r['id']for r in rows)==set(o['id']for o in origins)
    assert sum(r['M']!=None for r in rows)==7605
    checks=Counter()
    for key,values in read('cross').items():
        for tag,v in facts[key].items():
            if tag not in values:checks['missing']+=1
            elif not math.isclose(v,values[tag],abs_tol=.000001):
                checks['mismatch']+=1;print(key,tag,v,values[tag])
            else:checks['matched']+=1
    print(len(read('cross')),'issuer filings checked against SEC Companyfacts',dict(checks))
    assert not checks['mismatch']
    assert leverage(dict(Assets=5,CashAndCashEquivalentsAtCarryingValue=1))is None
    assert leverage(dict(Assets=5,CashAndCashEquivalentsAtCarryingValue=1,DebtCurrent=2,LongTermDebtCurrent=1,LongTermDebtNoncurrent=3))==-.8
    for r in rows:
        cutoff=str(r['y'])+'-09-30'
        assert r['filed']<=cutoff and all(hist[k]['cik']==r['cik']and hist[k]['filed']<=r['filed']for k in r['history'])
        assert not r['known']or r['known']<=str(r['y']+3)+'-09-30'
    results=json.loads((P/'results.json').read_text())
    for method in ('primary','neutral'):
        groups=defaultdict(list)
        for r in rows:
            if method in r:groups[r['y'],r['industry']].append(r)
        z=results[method]
        assert len(groups)==z['cells']
        for k in ('quality','ld'):
            for a in groups.values():
                top=sorted(a,key=lambda r:(-r[method][k],int(r['cik'])))[:len(a)//3]
                assert len(top)>=2 and all(r[method][k+'Tier']=='high'for r in top)
            chosen=[r for r in rows if method in r and r[method][k+'Tier']=='high']
            seen=[r for r in chosen if r['M']!=None]
            q=z[k+'_high'];assert q['n']==len(chosen)and q['matched']==len(seen)
            assert q['events']==sum(r['M']-r['m']<=-.03 for r in seen)
        print(method,z['total']['n'],z['cells'],'cells audited')
if __name__=='__main__':main()
