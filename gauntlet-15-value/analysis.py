from statistics import mean,median
from collections import defaultdict, Counter
from inputs import P,read,save
from signals import cfg,build,providers,insiders
import json

def growth(rows,h,bps,rebalance):
    cost=bps/10000
    if not rebalance:return mean(r[f'f{h}'] for r in rows)*(1-cost)**2
    wealth=1-cost
    live=rows
    for j in range(1,h+1):
        returns=[r[f'f{j}']/r.get(f'f{j-1}',1) for r in live]
        wealth*=mean(returns)
        if j==h:break
        remaining=[r for r in live if not r[f'exit{j}']]
        if not remaining:break
        # Sell exited positions and trade surviving weights back to equality.
        total=sum(returns)
        turnover=sum(abs(x/total-(0 if r[f'exit{j}'] else 1/len(remaining))) for r,x in zip(live,returns))
        wealth*=1-cost*turnover
        live=remaining
    return wealth*(1-cost)

def cohort(year,h,long,other,pool,rebalance):
    def perf(bps,reset):
        a,b,c=[growth(g,h,bps,reset)for g in (long,other,pool)]
        return dict(net=100*(a-1),spread=100*(a-b),excess=100*(a-c))
    a,b=cfg['sidesBps']
    base=perf(a,rebalance)
    stress=perf(b,rebalance)
    industries=defaultdict(list)
    for r in pool:industries[r['industry']].append(r[f'f{h}'])
    adjusted=[r[f'f{h}']-mean(industries[r['industry']]) for r in long]
    return dict(year=year,n=len(long),eligible=len(pool),exits=sum(r[f'exit{h}'] for r in long),
                **base,grossSpread=perf(0,rebalance)['spread'],staticSpread=perf(a,False)['spread'],
                stressSpread=stress['spread'],stressExcess=stress['excess'],
                staticIndustryExcess=100*mean(adjusted),symbols=[r['ticker'] for r in long])

def summarize(series,h,primary):
    if not series:return dict(n=0,passGate=False)
    avg={k:mean(r[k] for r in series) for k in ('net','spread','excess','stressSpread','stressExcess','staticSpread','staticIndustryExcess','grossSpread')}
    last=0
    disjoint=[]
    for r in series:
        if r['year']>=last:
            disjoint.append(r['year'])
            last=r['year']+(2 if h==17 else h)
    wins=sum(r['stressExcess']>0 for r in series)
    loo=min(mean(r['stressSpread'] for r in series if r!=s) for s in series) if len(series)>1 else None
    promote=primary and h==cfg['primaryHorizon'] and len(disjoint)>=5 and wins>len(series)/2 and min(avg['stressSpread'],avg['stressExcess'],loo)>0
    return dict(n=len(series),positions=sum(r['n'] for r in series),**avg,spreadWins=sum(r['spread']>0 for r in series),
                stressPoolWins=wins,medianExcess=median(r['excess'] for r in series),minDropYearSpread=loo,disjoint=disjoint,passGate=promote)

def baskets(rows,k):
    if k.startswith('losers'):
        tag='prior'+k[-2:]
        pool=sorted([r for r in rows if r[tag] is not None],key=lambda r:(r[tag],r['cik']))
        n=cfg['reversalCount']
    elif k in ('book','earnings','cash','size','composite','cfo'):
        pool=sorted([r for r in rows if r.get(k,0)>0],key=lambda r:(-r[k],r['cik']))
        n=int(len(pool)*cfg['fraction'])
    else:
        pool=rows
        if k=='ncav':pool=[r for r in rows if k in r]
        if k=='buyback':pool=[r for r in rows if 'accession' in r]
        if k=='held':pool=[r for r in rows if r['held'] is not None]
        if k=='clusterValue':pool=[r for r in rows if r['value']]
        def selected(r):
            if k=='ncav':return r[k]*cfg['ncavPrice']>=1
            if k=='buyback':return r.get(k,0)>=cfg['repurchaseYield']
            if k=='clusterValue':return r['cluster']
            return r[k]
        return [r for r in pool if selected(r)],pool,pool
    assert 0<n<=len(pool)//2
    return pool[:n],pool[-n:],pool

def run():
    april,dec=build(True),build(False)
    out={}
    detail={}
    for k in cfg['primary']+cfg['diagnostic']+['held']:
        reset=k in cfg['primary']+['cfo','size','composite']
        for h in ([17] if k=='losers60' else [3] if k=='losers36' else cfg['horizons'] if reset else [1]):
            series=[]
            for y,rows in (april if reset else dec).items():
                assert len({r[f'f{h}'] is None for r in rows})==1
                if rows[0][f'f{h}'] is None:continue
                a,b,c=baskets(rows,k)
                if a:series.append(cohort(y,h,a,b,c,reset))
            name=f'{k}_{h}'
            detail[name]=series
            out[name]=summarize(series,h,k in cfg['primary'])
            s=out[name]
            print(name,s['n'],s.get('positions'),*[round(s.get(i,0),2)for i in ('net','spread','excess','spreadWins','staticIndustryExcess')])
    published={k:[[sum(r[i]>0 for r in v if len(r)>i),sum(len(r)>i for r in v)]for i in range(3)] for k,v in read('published.json').items()}
    positions=[r for rows in dec.values() for r in rows if r['held']]
    api=Counter()
    for r in read('finance.json'):
        if r.get('failed'):api['unavailable']+=1;continue
        obs=insiders[r['y']][r['c']]
        assert obs['cluster']
        target={t['accession'] for t in obs['evidence'] if t['purchases']}
        api['returned']+=1
        api['truncated']+=int(r['truncated'])
        api['errors']+=r['errors']
        api['coveredPurchaseAccessions']+=int(target<=set(r['accessions']))
    coverage=dict(positions=sum(map(len,providers().values())),matched=len(positions),
                  valueOverlap=sum(r['value'] for r in positions),financeInsiders=api,
                  annualRows=sum('accession' in r for g in april.values() for r in g),
                  ncavRows=sum('ncav' in r for g in dec.values() for r in g))
    print(coverage)
    save('cohorts.json.gz',detail)
    (P/'results.json').write_text(json.dumps(dict(published=published,coverage=coverage,summary=out),sort_keys=True,indent=2,allow_nan=False)+'\n')

if __name__=='__main__':run()
