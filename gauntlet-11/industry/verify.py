import json
from statistics import mean
from math import prod,isclose
from panel import read
from metrics import spread
import numpy as np

def check():
    p=json.load(open('panel.json'))
    results=json.load(open('results.json'))
    data=[r for r in read('audit.json.gz') if not r['virgin']]
    assert len(data)==1485 and len(p)==138
    assert isclose(spread(np.array([1.,-1.]),np.ones(2)),-.004)
    for r in data:
        assert max(r['filed'],r['date'])<=f"{r['y']}-12-20"<r['entry']<=r['stop']
    for rec in p:
        rows=[r for r in data if r['y']+1==rec['y'] and r['industry']==rec['sic']]
        assert len(rows)==rec['n']>=3
        assert isclose(mean(prod(r['monthly']) for r in rows),rec['factor'])
        assert (rec['flow'] is not None)==(rec['flowN']>=2)
    for row in results['trials']['gap']['annual']:
        a=[r for r in p if r['y']==row['year']]
        for key in ('gap','naive','mom','value'):
            scores=[sum(int(r[key]>s[key])-int(r[key]<s[key]) for s in a) for r in a]
            scale=sum(max(x,0) for x in scores)
            pnl=sum((v*(r['factor']-1)-abs(v)*.001*(1+r['factor']))/scale
                    for v,r in zip(scores,a))
            assert abs(row[key]-pnl)<1e-10
    assert len(results['trials']['gap']['annual'])==11
    assert not results['passed']
    print('PASS: filing dates, monthly paths, flow coverage, annual portfolios, costs and decision')

if __name__=='__main__':check()
