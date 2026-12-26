from collections import defaultdict,Counter
from statistics import mean,median
from math import ceil
from random import Random
from engine import read,save,cfg,value

keys=['valuation','momentum','profitability']
groups=['company','period','joint']

def select(g,i):
    return sorted([r for r in g if r['estimates'][i]['invest']],
        key=lambda r:(-r['estimates'][i]['score'],r['cik']))[:ceil(.2*len(g))]

def portfolios(g,i):
    picks=select(g,i)
    n=len(picks)
    output=dict(engine=picks,all=g)
    ranks=defaultdict(list)
    for k in keys:
        order=sorted(g,key=lambda r:(-r[k],r['cik']))
        output[k]=order[:n]
        for j,r in enumerate(order):ranks[r['cik']].append(j/len(order))
    ids={r['cik'] for r in picks}
    pool=[r for r in g if r['cik'] not in ids]
    def distance(a,b):
        return sum((x-y)**2 for x,y in zip(ranks[a['cik']],ranks[b['cik']]))
    output['matched']=[min(pool,key=lambda b:(distance(a,b),b['cik'])) for a in picks]
    return output

def net(r,cost):return r['factor']*(1-cost/10000)**2-1

def stats(series,cost):
    annual={y:mean(net(r,cost)for r in g) if g else 0 for y,g in series.items()}
    v=[net(r,cost)for g in series.values() for r in g]
    hi=[x for x in v if x>0]
    lo=[-x for x in v if x<0]
    return dict(n=len(v),net=mean(annual.values()),annual=annual,hit=len(hi)/len(v)if v else None,
                payoff=mean(hi)/mean(lo) if hi and lo else None)

def operating(rows,i):
    pairs=[]
    for r in rows:
        a=r['actual']
        if not a:continue
        e=r['estimates'][i]
        error=(value(r['sales'],a['growth'],a['margin'],cfg['rates'][i])-r['ev'])/r['cap']
        pairs.append((e['prob'],error>0,e['persistence'],error))
    if not pairs:return {}
    hi=Counter(p for p,t,_,_ in pairs if t)
    lo=Counter(p for p,t,_,_ in pairs if not t)
    auc=sum(nx*ny*((x>y)+.5*(x==y))for x,nx in hi.items()for y,ny in lo.items())/(hi.total()*lo.total()) if hi and lo else None
    calibration={}
    for k in range(5):
        bucket=[(p,t)for p,t,_,_ in pairs if min(4,int(p*5))==k]
        if bucket:calibration[k]=[len(bucket),mean(p for p,t in bucket),mean(t for p,t in bucket)]
    return dict(n=len(pairs),auc=auc,actualBeat=hi.total()/len(pairs),predicted=mean(x[0]for x in pairs),
        medianEquityGap=median(x[3]for x in pairs),brier=mean((p-t)**2 for p,t,_,_ in pairs),
        persistenceBrier=mean((b-t)**2 for _,t,b,_ in pairs),calibration=calibration)

def test(rows,i=0,cost=10):
    by=defaultdict(list)
    for r in rows:by[r['y']].append(r)
    funds=defaultdict(dict)
    rng=Random(19)
    random=[0.]*1000
    for y,g in sorted(by.items()):
        for name,p in portfolios(g,i).items():funds[name][y]=p
        n=len(funds['engine'][y])
        if n:
            values=[net(r,cost) for r in g]
            for j in range(len(random)):random[j]+=sum(rng.sample(values,n))/n/len(by)
    perf={k:stats(f,cost) for k,f in funds.items()}
    engine=perf['engine']
    calc=operating(rows,i)
    selected=[r for g in funds['engine'].values()for r in g]
    delta={k:engine['net']-v['net'] for k,v in perf.items() if k!='engine'}
    delta['random']=engine['net']-mean(random)
    passed=bool(all(funds['engine'].values()) and engine['net']>0 and min(delta.values())>0 and
        engine['payoff'] and perf['all']['payoff'] and engine['payoff']>perf['all']['payoff']
        and calc.get('auc') and calc['auc']>.5 and calc['brier']<.25)
    return dict(performance=perf,excess=delta,randomMean=mean(random),randomPercentile=mean(x<engine['net']for x in random),
        forecasts=calc,selectedForecasts=operating(selected,i),choices={y:[r['ticker']for r in g]for y,g in funds['engine'].items()},passed=passed)

def run():
    data=read('audit.json.gz')
    valid=[r for r in data if r['group']!='reference']
    former={r['cik'] for r in data if r['y']<2017}
    out=dict(holdouts={},sensitivity={},checks={})
    for cost in cfg['costs']:
        out['holdouts'][str(cost)]={g:test([r for r in valid if r['group']==g],cost=cost) for g in groups}
    out['passGate']=all(t['passed'] for group in out['holdouts'].values()for t in group.values())
    for i,w in enumerate(cfg['rates'][1:],1):
        out['sensitivity'][str(w)]={g:test([r for r in valid if r['group']==g],i) for g in groups}
    out['checks']['newLater']=test([r for r in valid if r['y']>=2017 and r['cik'] not in former])
    out['checks']['owner']=test([r for r in valid if r['owners']])
    out['checks']['jointUnseen']=test([r for r in valid if r['group']=='joint' and r['cik'] not in former])
    out['operating']=operating(valid,0)
    save('results.json',out)
    for g,t in list(out['holdouts']['10'].items())+list(out['checks'].items()):
        p=t['performance']
        print(g,p['all']['n'],p['engine']['n'],{k:round(v['net'],4)for k,v in p.items()},'auc',t['forecasts'].get('auc'),'brier',t['forecasts'].get('brier'))
    print(out['operating'])
if __name__=='__main__':run()
