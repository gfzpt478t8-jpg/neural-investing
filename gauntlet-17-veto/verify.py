from localdata import cfg,read,save
from study import select,costed,reject
from providers import compare
from statistics import mean
from math import isclose

data=read('audit.json.gz')
results=read('results.json')
prices=read('prices.json.gz')
votes,skipped=compare(read('providers.json.gz'))
assert len(votes)==5 and len(skipped)==1
for r in data:
    y=r['y']
    start=prices['calendar'][str(y)][1]
    end=prices['calendar'][str(y+1)][1]
    assert r['filed']<=f'{y}-03-31'<start<end
    q=prices['quotes'][r['ticker']]
    assert r['factor']==q[end][1]/q[start][1]
    assert r['owners']==votes[y][r['cusip']]
assert len({(r['y'],r['cik'])for r in data})==len(data)
rows=select(data,'original')
assert all(r['bp']<=100 for r in select(data,'clean'))
for bps in cfg['bps']:
    test=results['costs'][str(bps)]
    for tag,g in [('base',rows),('kept',[r for r in rows if not any(r['flags'].values())])]:
        z=test['full'][tag]
        severe=[r['cik'] for r in g if r['factor']<=.8/(1-bps/10000)**2]
        assert len(severe)==z['severe'] and len(set(severe))==z['severeIssuers']
        annual=[mean(r['factor'] for r in g if r['y']==y)*(1-bps/10000)**2-1 for y in cfg['formation']]
        assert isclose(mean(annual),z['net'])
    assert test['full']['base']['severeIssuers']>=100
    assert not test['passed'] and test['full']['reduction']<.30
assert results['variants']['original']['base']['severeIssuers']==214
assert results['sensitivity']['noPrior']['base']['severeIssuers']>=100
assert all(t['base']['severeIssuers']>=100 for t in results['variants'].values())
assert not reject(dict(flags=dict.fromkeys(cfg['flags'])),'any')
first={}
for r in sorted(rows,key=lambda x:x['y']):
    if costed(r,10)<=-.2:first.setdefault(r['cik'],r)
removed=[r for r in rows if reject(r,'any')]
events=read('coverage.json')['events']
known=[r for r in events if r['flags'] is not None]
check=dict(firstSevere=len(first),firstBlocked=sum(reject(r,'any') for r in first.values()),
    profitableRejected=sum(costed(r,10)>0 for r in removed),bigWinnersRejected=sum(costed(r,10)>=.2 for r in removed),
    events=len(events),withPriorFiling=len(known),eventsFlagged=sum(reject(r,'any') for r in known),
    providerPairs=len(read('providers.json.gz'))-len(skipped),omitted=skipped)
capex=read('capex.json')
found=[]
for y in cfg['formation']:
    for r in read(f'facts{y}.json.gz'):
        for period,acc,value in capex.get(r['cik'],[]):
            if (r['end'],r['id'])==(period,acc) and r['now']['capex'] is not None and value is not None:
                found.append(isclose(r['now']['capex'],value/1e6,abs_tol=.001))
check.update(capexComparable=len(found),capexAgree=sum(found))
save('checks.json',check)
print(check)
