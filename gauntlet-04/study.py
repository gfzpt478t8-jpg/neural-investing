"""Calendar portfolios. Forecast and evaluation are separate steps."""
from inputs import *
from math import comb,prod
from statistics import mean
from scipy.special import ndtri
YEARS=range(2015,2026)
def net(rows,cost=.001):
    return mean(r['factor'] for r in rows)*(1-cost)/(1+cost)-1
def select(rows,score='p',cost=.001):
    b=sorted(rows,key=lambda a:(-a[score],-a['ratio'] if score in ('p','down','up') else 0,a['key']))
    n=len(b)//3
    assert n>=2
    hi=b[:n];lo=b[-n:]
    return dict(n=len(b),k=n,hi=net(hi,cost),lo=net(lo,cost),spread=net(hi,cost)-net(lo,cost),
                buy=[r['ticker'] for r in hi],low=[r['ticker'] for r in lo])
def summarize(ar):
    n=len(ar);cnt=sum(x>0 for x in ar);p=min(1.,2*sum(comb(n,k)for k in range(min(cnt,n-cnt)+1))/2**n)
    return dict(mean=mean(ar),median=median(ar),wins=cnt,n=n,sign=p)
def crps(x,t):
    a=np.sort(x)
    return float(np.mean(abs(a-t))-np.mean(a*(2*np.arange(len(a))+1-len(a)))/len(a))
def evaluate(rows,z):
    result={};baseline=ndtri((np.arange(4096)+.5)/4096)
    for k in ('g','m'):
        due=[r for r in rows if r['year']<=2023]
        valid=[]
        for r in due:
            sales=r['future3_sales']
            if not sales or sales<=0 or (k=='m' and r['future3_ebit'] is None):continue
            t=(sales/r['sales'])**(1/3)-1 if k=='g' else r['future3_ebit']/sales
            dist=z[k][r['ix']]
            base=(r['base']+.10*baseline)if k=='g'else(r['m']+.07*baseline)
            l,mid,h=quantile=np.quantile(dist,[.1,.5,.9])
            r[k+'Actual']=t
            valid.append([l<=t<=h,abs(mid-t),crps(dist,t),crps(base,t),h-l,t>mid,abs(np.median(base)-t)])
        v=np.asarray(valid).mean(axis=0).tolist()
        result[k]=dict(zip(['coverage','mae','crps','simple','width','beat','simpleMAE'],v),n=len(valid),due=len(due),missing=len(due)-len(valid))
    both=[r for r in rows if 'mActual'in r and 'gActual'in r]
    result['joint']=dict(n=len(both),inside=sum(all(lo<=r[k+'Actual']<=hi for k,(lo,_,hi)in zip(['g','m'],r['quantiles']))for r in both))
    return result
def analyze(label,j,signals,z):
    src=read('raw/'+label);allrows=src['rows']
    obs={r['key']:r for r in allrows}
    rows=[obs[s['key']]|s|{'ix':i}for i,s in enumerate(signals) if s['group']==j]
    by={y:[r for r in rows if r['year']==y]for y in YEARS}
    annual=[]
    for y,ls in by.items():
        a=select(ls)
        for i,r in enumerate(sorted(ls,key=lambda r:(-r['p'],-r['ratio'],r['key']))):
            r.update(rank=i+1,bucket='High'if i<a['k'] else 'Low'if i>=len(ls)-a['k'] else 'Middle')
        common=[r for r in ls if 'gap'in r]
        a.update(year=y,eligible=net(ls),universe=net([r for r in allrows if r['year']==y]),spy=src['annual'][y-2015]['spy'],
                 cost=select(ls,cost=.005)['spread'],prior=select(common,'gap')['spread'],same=select(common)['spread'],common=len(common))
        for k in ('down','up','center','yld','growth'):a[k]=select(ls,k)['spread']
        assert abs(a['prior']-src['annual'][y-2015]['spread'])<1e-8
        annual.append(a)
    def series(k):return [a[k]for a in annual]
    stats={k:summarize(series(k))for k in ['spread','cost','prior','same','down','up','center','yld','growth']}
    stats['later']=summarize(series('spread')[-3:]);stats['early']=summarize(series('spread')[:-3])
    cagr={k:prod(1+v for v in series(k))**(1/11)-1 for k in ['hi','lo','eligible','universe','spy']}
    def drop(test):
        a=[select([r for r in ls if test(r)])['spread']for ls in by.values()]
        return dict(mean=mean(a),later=mean(a[-3:]))
    def entity(r):return {'1288776':'1652044','1001039':'1744489'}.get(r['cik'],r['cik'])
    omit={c:drop(lambda r:entity(r)!=c)for c in sorted({entity(r)for r in rows})}
    worst=min(omit,key=lambda c:omit[c]['mean']);best=max(omit,key=lambda c:omit[c]['mean'])
    loo=[mean(a['spread']for a in annual if a['year']!=y)for y in YEARS]
    quality=drop(lambda r:not r['mixed'] and 'Noncurrent debt only' not in r['notes'] and r['ticker']!='CAT')
    tests={'At least 8 positive years':stats['spread']['wins']>=8,'Each later year positive':stats['later']['wins']==3,'Two-sided sign p under 0.05':stats['spread']['sign']<.05,
        'Beat sales yield':stats['spread']['mean']>stats['yld']['mean'],'Beat G03 on common rows':stats['same']['mean']>stats['prior']['mean'],
        'Positive at 50 bp per side':stats['cost']['mean']>0,'Positive under both rate shocks':min(stats[k]['mean']for k in ['down','up'])>0,
        'Positive after any single issuer or year removal':min(min(loo),omit[worst]['mean'])>0}
    calib=evaluate(rows,z)
    buckets=[]
    for lo,hi in [(0,.2),(.2,.4),(.4,.6),(.6,.8),(.8,1.0001)]:
        part=[r for r in rows if lo<=r['p']<hi]
        if part:buckets.append(dict(low=lo,n=len(part),avg=net(part),win=mean(r['factor']>1.001/.999 for r in part),relative=mean(net([r])-net(by[r['year']]) for r in part)))
    return dict(annual=annual,stats=stats,cagr=cagr,checks=tests,omissions=omit,worst=worst,best=best,loo=[min(loo),max(loo)],quality=quality,calibration=calib,bins=buckets,rows=rows,
        excluded=[r for r in allrows if r['key'] not in {s['key']for s in rows}])
if __name__=='__main__':
    signals=read('signals')
    with np.load('paths.npz')as raw:z={k:raw[k]for k in ['g','m']}
    for j,k in enumerate(['primary','dow']):
        d=analyze(k,j,signals,z);save(k,d)
        print(k,d['stats']['spread'],d['stats']['later'])
        print({t:round(x['mean']*100,2)for t,x in d['stats'].items()})
        print(d['cagr'],d['checks'],d['calibration'])
        print([(a['year'],round(100*a['spread'],1))for a in d['annual']]);print(d['bins'])
