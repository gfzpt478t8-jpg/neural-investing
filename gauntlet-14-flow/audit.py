"""Check thresholds, dates, known negative controls and event return accounting."""
from signals import load,vote
from statistics import mean
from math import isclose

h=dict(n=21,value=2100,sold=15/21,liquidated=700/2100)
assert vote(h,1,0,100,1)[1]==1
assert vote(h,1,2,100,2)[0]==0
assert vote(dict(h,sold=14/21),1,0,100,1)[1]==0
for y in (2013,2026):
    d=load(f'panel{y}.json.gz')
    assert all(max(v[2],v[4])<=f'{y}-11-30' for v in d['managers'].values())
    assert all(r['filed']<=f'{y}-11-30' and r['shareDay']<=r['filed'] for r in load(f'firms{y%100}.json'))
    out=load('results.json')[str(y)]
    assert len(out['rows'])==out['coverage']['scored'] and out['coverage']['dual']>0
    for r in out['rows']:
        assert 0<=r['pressure']+r['isolated']<=r['fraction']+1e-10
    print(y,out['coverage'])
for label,times in load('event-results.json').items():
    for k,r in times.items():
        assert len(r['gross'])==dict(deletions=6,confirmed=5,forecastClean=4)[label]
        assert isclose(r['net'],mean(f-r['index']-.001*(2+f+r['index']) for f in r['gross'].values()))
print('PASS: threshold, split, time, coverage and event checks')
