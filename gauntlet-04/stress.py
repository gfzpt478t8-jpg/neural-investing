"""Supplementary checks, kept separate from frozen rankings."""
from statistics import mean
from paths import *
from study import select,net,YEARS,summarize,crps
def rerank(ls,score,fee=.001):
    result=select(ls,score,fee)
    return result['spread'],set(result['buy'])
def stress(j,name):
    src=read(name);rs=src['rows'];hist=read('capital/annual');frames=list(samples())
    accum={k:[]for k in ('isolated','margin','yieldEBIT','simple','equal','winnerCap','noOverlap','fixed','sim','active','excess','flat','exNegative')}
    seeds=[[]for _ in range(8)];same=[];cal=[]
    for y in YEARS:
        ls=[r for r in rs if r['year']==y]
        cross={v['cik']for g,v in frames if g!=j and v['year']==y}
        clean=[r for r in ls if r['cik'] not in cross]
        if len(clean)>=6:accum['noOverlap'].append(select(clean)['spread'])
        a=select(ls)
        accum['active'].append(a['hi']-net(ls));accum['excess'].append(a['hi']-src['annual'][y-2015]['spy'])
        accum['margin'].append(select(ls,'m')['spread'])
        accum['winnerCap'].append(select([r|{'factor':min(2,r['factor'])}for r in ls])['spread'])
        accum['exNegative'].append(select([r for r in ls if r['m']>0])['spread'])
        accum['yieldEBIT'].append(select([r|{'q':r['ebit']/r['ev']}for r in ls],'q')['spread'])
        pi,si,zi=vintage(y,hist,[(g,v)for g,v in frames if g==j]);_,_,pairs=vintage(y,hist,frames)
        var={k:[]for k in ('isolated','fixed','flat')}
        resamples=[[]for _ in seeds]
        # Only earlier annual results available by now. Certificates from up to April of formation+4.
        past=[r for r in rs if r['year']<=y-4 and 'mActual'in r]
        def err(r):
            lo,mid,hi=r['quantiles'][1];t=r['mActual']
            return abs(t-mid)/max(.001,hi-mid if t>mid else mid-lo)
        if len(past)>=20:
            err_sorted=sorted(map(err,past));scale=err_sorted[int(np.ceil(.8*(len(past)+1)))-1]
            test=[r for r in ls if 'mActual'in r]
            if test:cal.append(dict(year=y,n=len(test),history=len(past),scale=scale,before=sum(err(r)<=1 for r in test),after=sum(err(r)<=scale for r in test)))
        for r in ls:
            spot=r['ev']/r['sales'];f=r['params'];m=f[0];seed=r['seed']
            def alt(params,innov,offset=0,flat=False):
                G,M,T,H,W,R=drivers(params,innov,seed+offset)
                if flat:M=np.full_like(M,m)
                ev=valuation(m,G,M,T,H,W,R)
                return r|dict(p=float(np.mean(ev>spot)),ratio=float(np.median(ev)/spot))
            isolated,_=parameters(r,pi,si,f[5])
            var['isolated'].append(alt(isolated,zi))
            fixed=list(f);fixed[5]=.1
            var['fixed'].append(alt(fixed,pairs))
            var['flat'].append(alt(f,pairs,flat=True))
            for i,ls2 in enumerate(resamples):ls2.append(alt(f,pairs,1000003*(i+1)))
        for k,b in var.items():accum[k].append(select(b)['spread'])
        for i,b in enumerate(resamples):
            spread,buy=rerank(b,'p');seeds[i].append(spread);same.append(len(buy.intersection(a['buy']))/a['k'])
    seedMeans=[mean(v)for v in seeds]
    save(name+'-stress',dict(tests={k:summarize(v)for k,v in accum.items()if v},cal=cal,seedMeans=seedMeans,intersection=mean(same)))
    print(name,[(k,len(v),round(mean(v)*100,2))for k,v in accum.items()if v],seedMeans,mean(same),cal)
if __name__=='__main__':
    for j,k in enumerate(['primary','dow']):stress(j,k)
