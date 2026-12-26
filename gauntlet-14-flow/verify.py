from signals import load,build,vote
from study import calc
from statistics import mean
from collections import Counter
import json

def verify(y):
    d=load(f'panel{y}.json.gz')
    data=load('results.json')[str(y)]
    a=data['rows']
    q=load(f'quotes{y}.json')
    roster={r['ticker']:r for r in d['positions']}
    buys=load('added.json')[str(y)]
    high=Counter()
    offset=Counter()
    severe=Counter()
    excluded=load('../gauntlet-12-industry/exclude.json')
    banned=set(excluded['market'])
    symbols=set(excluded['ticker'])
    for k in ('old','new'):
        for r in load('../gauntlet-12-industry/'+k+'.json'):
            banned.add(r['cik'])
            symbols.add(r['ticker'])
    assert len({r['cik'] for r in a})==len(a)
    for r in a:
        assert r['cik'] not in banned and r['ticker'] not in symbols
        item=roster[r['ticker']]
        p=item['p']
        votes=[]
        for c,(x,z) in item['h'].items():
            assert max(d['managers'][c][2::2])<=str(y)+'-11-30'
            h=d['stats'][c]
            z=z/item['ratio']
            sold=x-z>1e-6
            count=h['n']-(x>0)
            value=h['value']-p*x
            reduced=h['value']*h['liquidated']-max(0,x-z)*p
            pressure=sold and value>0 and (round(h['sold']*h['n'])-1)>=.7*count and reduced>=.3*value
            if pressure:
                high[c]+=1
                offset[c]+=buys[c]>=reduced
                severe[c]+=reduced-buys[c]>=.3*value
            votes.append((int(pressure),int(pressure and reduced-buys[c]>=.30*value),int(sold)-int(z>x+1e-6)))
        gross,r['netcut'],direction=map(mean,zip(*votes))
        assert abs(gross-r['pressure'])<1e-9 and abs(direction-r['selling'])<1e-9
    for key in ('pressure','selling'):
        score=[r[key]for r in a]
        w=[sum(int(x>v)-int(x<v)for v in score) for x in score]
        total=sum(max(0,x) for x in w)
        pnl=sum((v*(r['factor']-1)-abs(v)*.001*(1+r['factor']))/total for v,r in zip(w,a))
        assert abs(pnl-data['tests']['all'][key]['base']['net'])<1e-9
    return dict(highManagers=len(high),highSales=sum(high.values()),offsetSales=sum(offset.values()),
                netSales=sum(severe.values()),netManagers=sum(x>0 for x in severe.values()),
                netExposed=sum(x['netcut']>0 for x in a),netcut=calc(a,'netcut'),
                netControlled=calc(a,'netcut',neutral=True),healthy=calc([r for r in a if r['healthy']],'netcut'))

if __name__=='__main__':
    data=load('results.json')
    for key in ('cik','ticker'):
        assert not {x[key] for x in data['2013']['rows']}&{x[key] for x in data['2026']['rows']}
    out={y:verify(y) for y in (2013,2026)}
    print(out)
    json.dump(out,open('checks.json','w'),allow_nan=False,indent=2)
