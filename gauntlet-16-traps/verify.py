from engine import *
from exclusions import P
from statistics import mean
from math import isclose,ceil
import json

audit=read('audit.json.gz')
results=read('results.json')
rev=read('revenue.json')
records={r['id']:r for r in facts}
seen=set()
coverage={}
assert not results['passGate']
for w in cfg['windows']:
    cutoff,mark,entry,end=w
    label=cutoff[:4]+'-strict'
    group=audit[label]
    v=[r for r in group if r['value']]
    assert len(v)==ceil(len(group)/3)
    assert len({r['cik'] for r in group})==len(group)
    assert len({r['ticker'] for r in group})==len(group)
    matched=0
    for r in group:
        assert r['filed']<=cutoff<mark<entry<end
        assert r['cik'] not in blocked['forecast']+blocked['cik'] and r['ticker'] not in blocked['ticker']
        f=records[r['id']]
        assert f['end']<=f['filed'] and (not f['priorEnd'] or f['priorEnd']<f['end'])
        assert not r['anchor'] or cutoff>=quotes['cutoff']
        for period,accession,usd in rev.get(r['cik'],[]):
            if (period,accession)==(f['end'],f['id']):
                assert isclose(usd/1e6,f['now']['sales'],abs_tol=.001)
                matched+=1
        q=quotes['quotes'][r['ticker']]
        assert isclose(q[end][1]/q[entry][1],r['factor'])
        signs=list((r['core']|r['extra']).values())
        pos,neg=signs.count(True),signs.count(False)
        assert r['keep']==(pos>=neg and pos+neg>=6)
    for k,bps in zip(('base','stress'),cfg['costBps']):
        test=results['tests'][label][k]
        for kind,g in [('base',v),('kept',[r for r in v if r['keep']])]:
            net=[r['factor']*(1-bps/10000)**2-1 for r in g]
            assert isclose(mean(net),test[kind]['net'])
            assert sum(x<=-.2 for x in net)==test[kind]['severe']
        assert not test['passed']
    coverage[label]=dict(rows=len(group),revenueVerified=matched,linked=sum(r['anchor'] for r in group),
                         owned=sum(bool(r['managerCount']) for r in group),ownedValue=sum(bool(r['managerCount']) for r in v))
    if seen:assert not seen.intersection(r['cik'] for r in audit['2013-first'])
    seen.update(r['cik'] for r in group)
coverage.update(managers=len(read('providers.json.gz')),positions=votes.total(),distinctCUSIPs=len(votes),issuers=len(seen))
(P/'checks.json').write_text(json.dumps(coverage,indent=2,sort_keys=True)+'\n')
print(coverage)
