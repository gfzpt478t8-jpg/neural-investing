"""FCFF per dollar of current revenue. Price is used only for the threshold."""
from inputs import *
import time
N=4096
def quant(a):return np.quantile(a,[.1,.5,.9]).tolist()
def drivers(f,pairs,seed,n=N):
    m,g,mt,lt,h,w,r,gs,ms,ts=f
    rng=np.random.default_rng(seed)
    norm=(pairs-pairs.mean(0))/np.maximum(pairs.std(0),.005)
    z=norm[rng.integers(len(norm),size=n)]
    a,b,u,v,t,l=rng.standard_normal((6,n))
    # Blend paired empirical innovations with broad prior risk.
    x=.8*z[:,0]+.6*a;y=.8*z[:,1]+.6*(.25*a+np.sqrt(.9375)*b)
    G=np.clip(g+x*gs,-.45,.85);M=np.clip(mt+y*ms,-.4,.8)
    T=np.clip(np.exp(lt+ts*u),.15,12);H=np.clip(h*np.exp(v*.32),.75,9)
    W=np.clip(w+t*.011,.055,.17);R=np.clip(r*np.exp(.25*l+.1*y),.05,.35)
    return G,M,T,H,W,R
def valuation(m,G,M,T,H,W,R):
    s=1.;ev=0.
    for i in range(1,11):
        growth=G if i<=3 else .025+(G-.025)*2**(-(i-3)/H)
        delta=s*growth;s=s+delta
        op=s*(m+(M-m)*i/3 if i<3 else M)
        ev+=(op-.23*np.maximum(0,op)-np.maximum(delta,0)/T)/(1+W)**i
    return ev+s*1.025*np.maximum(0,M)*.77*(1-.025/R)/(W-.025)/(1+W)**10
def required(m,spot,G,M,T,H,W,R):
    # Terminal and explicit value are monotone in the target operating margin.
    lo,hi=-.5,1.
    def val(x):return valuation(m,G,x,T,H,W,R)
    if val(hi)<spot or val(lo)>spot:return None
    for _ in range(40):
        mid=(lo+hi)/2
        if val(mid)>spot:hi=mid
        else:lo=mid
    return (lo+hi)/2
def run():
    frames=list(samples());history=read('capital/annual');rates=read('raw/rates')
    out=[];F=[];E=[];spots=[];ys=[];cs=[];groups=[];gs=[];ms=[];timing=0
    for y in range(2015,2026):
        panel,sec,pairs=vintage(y,history,frames)
        q=rates[y-2015];assert q['asOf']==f'{y-1}-12-20'
        rate=[v['value']for v in q['observations']if v['value']!=None][-1]/100
        for j,r in frames:
            if r['year']!=y:continue
            f,meta=parameters(r,panel,sec,rate+.055)
            spot=r['ev']/r['sales'];m,g,mt,lt,h,w,roic,*_=f
            seed=401+int(r['cik'])*17+y*104729
            start=time.perf_counter_ns()
            dr=drivers(f,pairs,seed);G,M,T,H,W,R=dr
            ev=valuation(m,*dr);p=float(np.mean(ev>spot))
            timing+=time.perf_counter_ns()-start
            scenario=[float(np.mean(valuation(m,G,M,T,H,W+d,R)>spot))for d in (-.015,.015)]
            law=quant(np.maximum(0,ev*r['sales']-r['debtNet'])/r['cap']*r['spot'])
            line=[required(m,spot,x,mt,np.exp(lt),h,w,roic)for x in [g-.05,g,g+.05]]
            stats=dict(key=r['key'],group=j,year=y,cik=r['cik'],ticker=r['ticker'],p=p,
                value=law,ratio=float(np.median(ev)/spot),down=scenario[0],up=scenario[1],
                center=float(valuation(m,g,mt,np.exp(lt),h,w,roic)/spot),need=line,
                params=f.tolist(),quantiles=[quant(a)for a in dr],pairN=len(pairs),seed=seed,**meta)
            out.append(stats);F.append(f);E.append(np.log(np.maximum(.001,ev)));spots.append(spot)
            ys.append(y);cs.append(r['cik']);groups.append(j);gs.append(G);ms.append(M)
    save('signals',out)
    np.savez('paths.npz',key=[r['key'] for r in out],logEV=E,spot=spots,features=F,year=ys,group=groups,issuer=cs,g=gs,m=ms)
    print(len(out),min(x['pairN']for x in out),timing/1e6,'ms')
if __name__=='__main__':run()
