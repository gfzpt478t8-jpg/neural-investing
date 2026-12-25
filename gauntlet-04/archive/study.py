from gather import load,save,collections
from model import value,clip
from statistics import mean,median
from math import comb,prod
import numpy as np
GROUPS={'Technology':'AAPL ADBE ADP AMD AVGO CSGP CRWD CRM CSCO IBM INTC INTU MSFT MU NOW NVDA PLTR SNOW WDAY','Health':'AGN AGN-old AMGN BHC DHR HCA ILMN JNJ MRNA MRK PFE REGN SYK ZTS','Networks & media':'ATVI CHTR DIS GOOG GOOGL LBTYK META NFLX ROKU T TMUS VZ','Payments & data':'CPAY FIS MA MCO PYPL V XYZ','Consumer staples':'CL KO KHC PEP PG PM STZ WBA WMT','Industry & energy':'BA CAT CEG CVX DD-old DD DOW DOW-old EQT GE HON MMM PCG RTX SHW TDG VST XOM'}
def group(t):return next((g for g,v in GROUPS.items() if t in v.split()),'Consumer & retail')
def inputs(idx):
    if idx:
        a=load('index/composition')
        return {y:[{'ticker':t}for t in ts] for y,ts in a.items()},load('index/fund/panel'),load('index/market/panel'),load('index/events/panel')
    return load('pool'),load('fund/panel'),load('ret/panel'),load('events/panel')|load('special/panel')
def prepare(idx=False):
    a,f,ret,ev=inputs(idx)
    panel=[];mixed=load('fund/mixed')
    for y,ls in sorted(a.items()):
        assert len(ls)==(30 if idx else 20)
        for meta in ls:
            key=y+'-'+meta['ticker' if idx else 'cusip']
            x=f[key];p=ret.get(key,{})|ev.get(key,{})
            assert p['factor'] is not None and p['factor']>=0,key
            assert not x['filed'] or x['filed']<=y+'-12-20'
            assert not p['date'] or p['date']<=y+'-12-20'
            if not idx:assert x['ticker']==ret[key]['ticker'],key
            t=meta.get('ticker',x['ticker'])
            x={**x,'ticker':t}
            if key in mixed:
                x['notes']=x['notes']+['YTD comparison differs by over 5% from the original filing. Sales may mix reporting bases.']
            z=value(x,p)
            urls=[v for k,v in x['provenance'].items() if k.endswith('url')]+(p.get('sources') or p.get('provenance','').split(' | '))
            r=dict(meta,**{k:v for k,v in x.items() if k not in ('provenance','ticker')},year=int(y)+1,key=key,spot=p['price'],date=p['date'],factor=p['factor'],marketNote=p.get('notes',''),urls=[u for u in urls if u],mixed=key in mixed,sector=group(t),**z)
            r['ticker']=t
            for w in [8,12]:
                v=value(x,p,w/100)
                r['w'+str(w)]=v.get('gap')
            if not z['reason'] and x['future3_sales'] and int(y)<=2022:
                r['real']=(x['future3_sales']/x['sales'])**(1/3)-1
                r['known']=max(q['filed'] for q in x['provenance']['future3_sales'])
                r['surprise']=r['real']-r['implied']
            panel.append(r)
    return panel,ret
def net(rows,fee=.001):
    return mean(r['factor']for r in rows)*(1-fee)/(1+fee)-1
def portfolio(a,k='gap',fee=.001,assign=False):
    b=sorted((r for r in a if r.get(k)!=None),key=lambda r:(-r[k],r['key']))
    n=len(b)//3
    if n<2:return None
    h,l=b[:n],b[-n:]
    if assign:
        for i,r in enumerate(b):r.update(rank=i+1,bucket='High' if i<n else 'Low' if i>=len(b)-n else 'Mid')
    return dict(n=len(b),size=n,high=net(h,fee),low=net(l,fee),spread=net(h,fee)-net(l,fee),eligible=net(b,fee))
def summary(arr):
    n=len(arr)
    if not n:return {}
    pos=sum(v>0 for v in arr)
    p=min(1.,2*sum(comb(n,k)for k in range(min(pos,n-pos)+1))/2**n)
    loo=[mean(arr[:i]+arr[i+1:]) for i in range(n)] if n>1 else arr
    return dict(mean=mean(arr),median=median(arr),pos=pos,n=n,p=p,loo=[min(loo),max(loo)],cagr=prod(1+v for v in arr)**(1/n)-1 if min(arr)>=-1 else None)
def forecasts(rows):
    data=[r for r in rows if 'real'in r and r['root']=='exact']
    def features(ls):
        return np.array([[clip(r['growth'],-1,1),clip(r['m'],-1,1),clip(r['debtNet']/r['cap'],-2,2),clip(r['yld'],0,5),r['implied']]for r in ls])
    rng=np.random.default_rng(311)
    W=rng.normal(size=(5,12))/5**.5;b=rng.normal(size=12)*.5
    errs=collections.defaultdict(list);folds=[]
    for y in range(2015,2024):
        tr=[r for r in data if r['year']<=y-4 and r['known']<=f'{y-1}-12-20']
        te=[r for r in data if r['year']==y]
        if len(tr)<12 or not te:continue
        X,T=map(features,(tr,te));mu=X.mean(0);sd=X.std(0).clip(.01)
        X,T=[((a-mu)/sd).clip(-4,4)for a in (X,T)]
        Y=np.array([r['real']for r in tr]);truth=np.array([r['real']for r in te])
        def fit(a,d):
            m=a.mean(0);a=a-m
            return Y.mean()+(d-m)@np.linalg.solve(a.T@a+np.eye(a.shape[1])*5,a.T@(Y-Y.mean()))
        preds={k:np.array([r[k]for r in te])for k in ('base','implied')}
        preds.update(ridge=fit(X,T),tiny=fit(np.tanh(X@W+b),np.tanh(T@W+b)))
        fold=dict(year=y,n=len(te),train=len(tr))
        for k,v in preds.items():
            err=np.abs(truth-v).tolist();errs[k].extend(err);fold[k]=mean(err)
        folds.append(fold)
    return dict(folds=folds,n=sum(f['n']for f in folds),mae={k:mean(a) for k,a in errs.items()})
def study(idx=False):
    rows,ret=prepare(idx);annual=[]
    for y in range(2015,2026):
        a=[r for r in rows if r['year']==y]
        core=portfolio(a,assign=True)
        assert core
        c=dict(year=y,**core,all=net(a),spy=net([ret[str(y-1)+'-SPY']]))
        for tag,k in [('sales','yld'),('trail','growth'),('w8','w8'),('w12','w12'),('free','gap'),('cost','gap'),('exact','gap'),('trim','gap')]:
            subset=[r for r in a if not r['reason'] or tag in ('w8','w12')]
            if tag=='exact':subset=[r for r in subset if r['root']=='exact']
            if tag=='trim':subset=[r|{'factor':min(2,r['factor'])}for r in subset]
            q=portfolio(subset,k,{'cost':.005,'free':0}.get(tag,.001))
            c[tag]=None if not q else q['spread']
        annual.append(c)
    stats={k:summary([r[k]for r in annual if r[k]!=None])for k in annual[0] if k not in ('year','n','size')}
    for tag in stats:
        if tag not in ('high','low','all','eligible','spy'):stats[tag].pop('cagr',None)
    stats['reserve']=summary([v['spread']for v in annual[-3:]])
    stats['early']=summary([v['spread']for v in annual[:-3]])
    for tag in ("reserve","early"):stats[tag].pop("cagr",None)
    scored=[r for r in rows if 'gap'in r]
    def branch(a):
        due=[r for r in a if r['year']<=2023 and r['root']=='exact']
        observed=[r for r in due if 'real'in r]
        return dict(n=len(a),due=len(due),matches=len(observed),beat=sum(r['surprise']>0 for r in observed),**{k:median(r[k]for r in observed) if observed else None for k in ['implied','real','surprise','base','m']})
    detail={b:branch([r for r in scored if r['bucket']==b]) for b in ['High','Mid','Low']}
    by_sector={g:branch([r for r in scored if r['sector']==g])for g in sorted({r['sector']for r in scored})}
    result=dict(annual=annual,stats=stats,detail=detail,sectors=by_sector,forecast=forecasts(rows),reasons=collections.Counter(r['reason']for r in rows),roots=collections.Counter(r['root']for r in scored),rows=rows)
    save('dow' if idx else 'primary',result)
    print(result['reasons'],result['roots'],detail)
    for k in ['spread','early','reserve','sales','trail','w8','w12','cost','exact','trim','high','low','eligible','all','spy']:
        v=stats[k];print(k,*[round(v[j],4)for j in ['mean','median','p','pos','cagr'] if j in v])
    for c in annual:print(c['year'],c['n'],*[round(100*c[k],1) for k in ('high','low','spread','sales','all','spy')])
    print(result['forecast']['mae'])
if __name__=='__main__':
    import sys
    study()
    if 'both'in sys.argv:study(True)
