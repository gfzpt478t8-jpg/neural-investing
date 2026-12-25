"""Price-implied margin test. Operating forecasts never see the return fields."""
from peers import *
from scipy.stats import rankdata,binomtest
from statistics import median,mean
import sys
sys.path.insert(0,'baseline')
from paths import valuation,required
names=['primary','dow','berkshire']
def extra():
    rec=read('extra_facts');fix=read('fix/bridges') if Path('fix/bridges.json').exists()else {}
    excluded=[];rows=[]
    for a in read('extra/positions'):
        y,t=a['year']-1,a['ticker'];k=f'{y}-{t}';x=rec.get(k,{})|fix.get(k,{})
        reason=None
        if t in 'WFC USB AXP GS BK MTB BAC JPM PNC C COF ALLY NU LBTYA LSXMK STOR STNE TSM SU'.split():reason='financial, foreign reporter, REIT or tracker'
        elif not all(x.get(j) for j in ('shares','sales','prior_sales'))or x['prior_sales']<=0 or x['ebit']==None or x['cash']==None:reason='incomplete operating statement'
        elif x['debt']==None and t not in ('SNOW','V'):reason='missing debt'
        elif not a.get('spot'):reason='missing spot'
        if reason:excluded.append([k,reason]);continue
        cap=x['shares']*a['spot'];net=(x['debt']or 0)+(x.get('minority')or 0)-x['cash']
        if cap+net<=0:excluded.append([k,'EV']);continue
        rows.append(a|x|dict(key=k,cap=cap,debtNet=net,ev=cap+net,m=x['ebit']/x['sales'],growth=x['sales']/x['prior_sales']-1))
    rows+=read('baseline/berkshire')['positions']
    excluded.extend([['2024-'+t,why]for t,why in read('baseline/berkshire')['excluded']])
    return rows,excluded
def shape(r,book,group):
    c=r['cik'];y=r['year']-1;cut=f'{y}-12-20'
    assert max(r['filed'],r['date'])<=cut and r['spot']>0 and r['ev']>0
    z=max((x for x in book[c] if x['filed']<=cut),key=lambda x:x['filed'],default={})
    f=r.get('future3_sales');e=r.get('future3_ebit')
    good=y<=2022 and f and f>0 and e!=None
    return dict(y=y,year=y+1,cik=c,group=group,ticker=r['ticker'],key=r['key'],industry=z.get('industry',-1),
          sicSource=z.get('id'),ev=r['ev'],cap=r['cap'],net=r['debtNet'],s=r['sales'],m=r['m'],g=r['growth'],
          date=r['date'],spot=r['spot'],filed=r['filed'],factor=r.get('factor'),G=(f/r['sales'])**(1/3)-1 if good else None,
          M=e/f if good else None,old=r.get('p'),oldRatio=r.get('ratio'),quality=-r['debtNet']/r['cap'],value=r['ebit']/r['ev'])
def price(r,pool,v,macro,w):
    m=r['m'];spot=r['ev']/r['s']
    def evaluate(a,w=w,flat=False):
        g=np.clip(a[:,0],-.45,.85);margin=np.clip(a[:,1],-.40,.80)if not flat else np.full(len(g),m)
        vals=valuation(m,g,margin,1.5,3,w,.1)/spot
        return float(np.mean(vals>1)),float(np.median(vals))
    for k,data,cost in [('score',v,w),('pool',pool,w),('macro',macro,w),('lower',v,w-.015),('higher',v,w+.015),('flat',v,w)]:
        r[k],r[k+'Tie']=evaluate(data,cost,k=='flat')
    g,mid=np.median(v,axis=0);g=float(np.clip(g,-.45,.85))
    def solve(g,w):
        lo,hi=-.5,1.
        while valuation(m,g,hi,1.5,3,w,.1)<spot:hi*=2
        while valuation(m,g,lo,1.5,3,w,.1)>spot:lo*=2
        for _ in range(45):
            t=(lo+hi)/2
            if valuation(m,g,t,1.5,3,w,.1)>spot:hi=t
            else:lo=t
        return (lo+hi)/2
    need=solve(g,w)
    r.update(w=w,need=need,gHat=g,mHat=mid,gap=mid-need if need!=None else None)
    if r['M']!=None:
        t=valuation(m,r['G'],r['M'],1.5,3,w,.1)/spot
        r.update(clears=bool(t>1),hindsight=t,surprise=r['M']-need if need!=None else None)
def score_all():
    obs,book=panel()
    for x in json.loads(gzip.decompress(Path('sec/allcodes.json.gz').read_bytes()))+read('classification'):
        book[x['cik']].append(x)
    br,ex=extra();data=[]
    for g in names:
        for r in (br if g=='berkshire'else read('baseline/'+g)['rows']):data.append(shape(r,book,g))
    rr=read('treasury')
    for y in range(2014,2025):
        a=[r for r in data if r['y']==y]
        p=Peers(obs,y);b,v,l=p.draws(a);_,macro,_=p.draws(a,True)
        rate=rr[y-2010];assert rate['decDate']<=f'{y}-12-20'
        w=rate['decTen']/100+.055
        for i,r in enumerate(a):
            r['local']=l[i];price(r,b[i],v[i],macro[i],w)
    return data,ex
def order(a,k):
    return sorted(a,key=lambda r:(-r[k],-r.get(k+'Tie',r.get('oldRatio')if k=='old'else 0),r['key']))
def adjust(a):
    X=np.column_stack([np.ones(len(a))]+[rankdata([r[k]for r in a]) for k in ('m','cap','quality','value','g')])
    s=rankdata([r['score']for r in a]);u=s-X@np.linalg.lstsq(X,s,rcond=None)[0]
    for r,e in zip(a,u):r['adjust']=float(e)
def ret(a):return mean(r['factor']for r in a)*999/1001-1
def summarize(v):
    n=len(v);k=sum(x>0 for x in v)
    if not n:return None
    return dict(n=n,avg=mean(v),med=median(v),wins=k,p=binomtest(k,n).pvalue)
def compare(rows):
    results=[];missed=[]
    for y in sorted(set(r['year']for r in rows)):
        a=[r for r in rows if r['year']==y];n=len(a)//3
        if n<2 or any(r['factor']==None for r in a):missed.append([y,len(a)]);continue
        adjust(a)
        q=dict(year=y,n=len(a),k=n,eligible=ret(a))
        for k in ['score','pool','macro','quality','value','flat','lower','higher','adjust','old']:
            if (k=='adjust' and len(a)<=6) or any(r[k]==None for r in a):continue
            s=order(a,k);q[k]=ret(s[:n])-ret(s[-n:])
        s=order(a,'score')
        q.update(top=ret(s[:n]),low=ret(s[-n:]),active=ret(s[:n])-ret(s),avoid=ret(s[:-n])-ret(s))
        for i,r in enumerate(s):r.update(rank=i+1,bucket='top' if i<n else 'low'if i>=len(s)-n else 'mid')
        results.append(q)
    if not results:return dict(annual=[],missed=missed)
    stats={k:summarize([q[k]for q in results if k in q])for k in results[0]if k not in ('year','n','k')}
    return dict(annual=results,stats=stats,missed=missed)
def surprise(rows):
    valid=[r for r in rows if r['y']<=2022 and r.get('bucket')]
    def outcomes(ls):
        a=[r for r in ls if r['M']!=None];b=[r for r in a if r['need']!=None]
        if not b:return dict(n=len(ls),observed=len(a))
        h=sum(r['clears'] for r in a)
        d=[r['surprise'] for r in b]
        return dict(n=len(ls),observed=len(a),minBias=median(d+[-1e20]*(len(ls)-len(b))),maxBias=median(d+[1e20]*(len(ls)-len(b))),
            movement=median(r['M']-r['m']for r in b),flatBias=median(r['m']-r['need']for r in b),solved=len(b),hit=h/len(a),lo=h/len(ls),hi=(h+len(ls)-len(a))/len(ls),
            score=mean(r['score']for r in a),bias=median(r['surprise'] for r in b),above=sum(r['surprise']>0 for r in b)/len(b),
            infeasible=sum(r['need']>1 for r in b),implied=median(abs(r['surprise']) for r in b),naive=median(abs(r['M']-r['m'])for r in b),
            model=median(abs(r['M']-r['mHat'])for r in b))
    return {k:outcomes([r for r in valid if k=='all'or r['bucket']==k])for k in ['top','mid','low','all']}
def run():
    data,ex=score_all();res={};seen=set()
    for g in names:
        a=[r for r in data if r['group']==g]
        res[g]=compare(a)|dict(rows=len(a),local=sum(r['local']>0 for r in a),noSIC=sum(r['industry']==-1 for r in a))
        res[g]['reality']=surprise(a)
        res[g]['overlap']=sum((r['y'],r['cik']) in seen for r in a)
        if g=='berkshire':
            clean=[r.copy() for r in a if (r['y'],r['cik'])not in seen]
            res[g]['novel']=compare(clean)
            stale={(z['year'],z['ticker']) for z in read('extra/positions') if z['stale']}
            res[g]['freshOnly']=compare([r.copy() for r in a if (r['year'],r['ticker'])not in stale])
            res[g]['noAON']=compare([r.copy() for r in a if r['ticker']!='AON'])
            res[g]['noGM']=compare([r.copy() for r in a if r['ticker']!='GM'])
        seen.update((r['y'],r['cik'])for r in a)
        print(g,len(a),res[g]['missed'],[(k,round(v['avg']*100,2),v['wins'])for k,v in res[g].get('stats',{}).items()])
    out=dict(results=res,unique=len(seen),excluded=ex)
    save('market',out);save('securities',data)
if __name__=='__main__':run()
