"""Offline cross-footing of the accounting bridges, excluding later outcomes from formation checks."""
from pathlib import Path
import re
import math,json
root=Path(__file__).resolve().parent
def read(n):return json.loads((root/n).read_text())
def close(a,b):return math.isclose(a,b,abs_tol=.000001)
def sumlines(ar):
    if len(ar)==3:
        fy,ytd,prev=ar
        assert fy['start']==prev['start'] and prev['end'][:4]==fy['end'][:4]
        return fy['value']+ytd['value']-prev['value']
    assert len(ar)==4
    return sum(i['value'] for i in ar)
rows=read('bridges.json')
assert len(rows)==31
for key,r in rows.items():
    year,ticker=key.split('-')
    if ticker=='SNOW':
        values=[int(t.replace(',', '')) for t in re.findall(r'\d[0-9,]+',r['bridgeEvidence']['liabilities'])][::2]
        assert len(values)==9 and sum(values[:4])==values[4] and sum(values[4:-1])==values[-1]
        assert r['end']==year+'-10-31' and r['filed']<=year+'-12-20' and r['debt']==0 and 'Total liabilities' in r['bridgeEvidence']['liabilities']
        continue
    assert r['end']==year+'-09-30' and r['filed']<=year+'-12-20'
    b=r['bridgeEvidence']
    if ticker=='GM':
        assert r['debt']==sum(b['components']) and len(b['components'])==4
        continue
    if ticker=='VRSN':
        assert close(r['debt'],sum(i['value']for i in b))
        assert all(i['filed']<=r['filed']for i in b)
        continue
    for t in ('sales','prior_sales','ebit','cash','debt','shares','minority'):
        if t in b:
            assert all(i['filed']<=r['filed']for i in b[t])
            if not b[t]:
                assert r[t] is None
                continue
            v=sumlines(b[t])if t in ('sales','ebit','prior_sales')else sum(i['value']for i in b[t])
        else:
            assert key=='2016-USG'and t in ('sales','ebit')
            v=sum(b['recast'][t])
        assert close(r[t],v),(key,t,v,r[t])
print(len(rows),'accounting bridges reconciled')
