from sources import P
import json,gzip
from collections import Counter
from statistics import mean

def load(file):
    path=P/file
    return json.loads(gzip.decompress(path.read_bytes()) if file.endswith('.gz') else path.read_bytes())

def vote(h,x,z,price,split):
    # A name cannot induce its own pressure classification.
    change=x-z/split
    sold=int(change>1e-6)
    count=h['n']-int(x>0)
    value=h['value']-price*x
    if value<=0:return (sold-int(change< -1e-6),0,0,sold)
    breadth=(round(h['sold']*h['n'])-sold)/count
    intensity=(h['liquidated']*h['value']-price*max(0,change))/value
    high=breadth>=.70 and intensity>=.30
    low=breadth<.50 and intensity<.15
    return sold-int(change< -1e-6),sold*high,sold*low,sold

def build(y):
    d=load(f'panel{y}.json.gz')
    firms={r['ticker']:r for r in load(f'firms{y%100}.json')}
    quotes=load(f'quotes{y}.json')
    previous=load('firms13.json') if y==2026 else []
    ids={r['cik'] for r in previous}
    tickers={r['ticker'] for r in previous}
    stats=Counter()
    rows=[]
    dates=('2012-10-31','2013-06-28','2013-09-30','2013-10-31','2013-11-29','2013-12-02','2013-12-31') if y==2013 else ('2025-10-31','2026-06-30','2026-09-30','2026-10-30','2026-11-30','2026-12-21','2026-12-24')
    t0,t2,t3,t10,t11,entry,end=dates
    for v in d['positions']:
        t=v['ticker']
        r=firms[t]
        if r['cik'] in ids or t in tickers:
            stats['repeat']+=1
            continue
        q=quotes.get(t,{})
        if not all(q.get(k) and min(q[k])>0 for k in (t2,t3,t11,entry,end)):
            stats['quotes']+=1
            continue
        if abs(q[t3][0]/q[t2][0]/(v['q']*v['ratio']/v['p'])-1)>.02:
            stats['priceMismatch']+=1
            continue
        votes={}
        for c,(x,z) in v['h'].items():
            if c in d['paired']:
                a=d['paired'][c]
                z2=a['current'].get(v['cusip'],0)
                x2=z2-a['delta'].get(v['cusip'],0)
                assert [x,z]==[x2,z2]
                x,z=x2,z2
            votes[c]=vote(d['stats'][c],x,z,v['p'],v['ratio'])
        selling,pressure,isolated,fraction=map(mean,zip(*votes.values()))
        row=dict(ticker=t,cik=r['cik'],industry=r['industry'],forecast=r['forecast'],n=len(votes),
                 selling=selling,pressure=pressure,isolated=isolated,fraction=fraction,
                 healthy=None if r['m'] is None or r['cfo'] is None else r['m']>0 and r['cfo']>0,
                 margin=r['m'],factor=q[end][1]/q[entry][1],split=v['ratio'])
        if r['bv'] is not None and r['shares']>=.1:
            row['value']=r['bv']/(r['shares']*v['q']*q[t11][0]/q[t3][0])
        if t0 in q and t10 in q and q[t0][1] and q[t10][1]:
            row.update(momentum=q[t10][1]/q[t0][1]-1,reversal=1-q[t11][1]/q[t10][1])
        if y==2013:
            for n,k in zip([1,3,6,12],['2014-01-02','2014-03-03','2014-06-02','2014-12-02']):
                if k in q:row['h'+str(n)]=q[k][1]/q[entry][1]
        elif '2026-12-01'in q:row['dec']=q[end][1]/q['2026-12-01'][1]
        rows.append(row)
    held={r['ticker'] for r in rows}
    managers={c for v in d['positions'] if v['ticker'] in held for c in v['h']}
    return rows,dict(stats,scored=len(rows),managers=len(managers),dual=len(managers&d['paired'].keys()),
        observed=sum(r['n'] for r in rows),high=sum(r['pressure']>0 for r in rows))
