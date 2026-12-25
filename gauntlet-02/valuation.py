"""Model USD millions. Rates in fractions."""
from prepare import read,save
from math import isfinite
def dcf(x,g,m,w=.10,turn=None,detail=False):
    if not (w>.025 and g>-.99 and min(x['sales'],x['shares'])>0):raise ValueError
    s=x['sales'];pv=0;rows=[]
    for i in range(1,11):
        growth=g+(.025-g)*max(0,i-5)/5
        margin=x['m0']+(m-x['m0'])*min(i/5,1.)
        delta=growth*s
        s+=delta
        ebit=s*margin
        nopat=ebit-.23*max(0,ebit)
        inv=max(0,delta)/(turn or x['turn'])
        fcff=nopat-inv
        pv+=fcff/(1+w)**i
        if detail:rows.append(dict(year=i,sales=s,ebit=ebit,nopat=nopat,investment=inv,fcff=fcff))
    tv=s*1.025*m*.77*(1-.025/.12)/(w-.025)/(1+w)**10
    if detail:return dict(ev=pv+tv,explicit=pv,terminal=tv,flows=rows)
    return pv+tv

def roots(f,start,end):
    a=start;y=f(a);found=[]
    for i in range(1,481):
        b=start+(end-start)*i/480
        z=f(b)
        if z*y<=0:
            lo,hi=a,b
            for _ in range(52):
                mid=(lo+hi)/2
                if f(lo)*f(mid)<=0:hi=mid
                else:lo=mid
            if not found or abs(found[-1]-hi)>1e-8:found.append(hi)
        a,y=b,z
    return found
def evaluate(x,w=.10,dm=0):
    m=x['margin']+dm;g=x['g']
    if m<=0:raise ValueError
    return (dcf(x,g,m,w)-x['ev'])/x['cap']
def solve(x):
    g=x['g'];m=x['margin']
    main=dcf(x,g,m,detail=True)
    byrate={}
    for rate in (.08,.10,.12):
        def residual(a,b):return (dcf(x,a,b,rate)-x['ev'])/x['cap']
        gr=roots(lambda a:residual(a,m),-.2,1.)
        mr=roots(lambda b:residual(g,b),0,.8)
        errs=[abs(residual(v,m)) for v in gr]+[abs(residual(g,v)) for v in mr]
        assert all(t<1e-4 for t in errs)
        byrate[str(round(rate*100))]=dict(g=gr,m=mr,residual=max(errs,default=None))
    cases=[(w,z) for w in (.08,.10,.12) for z in (-.05,0,.05) if m+z>0]
    scores=[evaluate(x,w,z) for w,z in cases]
    return dict(base=main,per_share=(main['ev']-x['net'])/x['shares'],score=evaluate(x),
       roots=byrate,low=min(scores),high=max(scores),positive=sum(t>0 for t in scores),tested=len(scores))
if __name__=='__main__':
    panel=read('panel')
    save('valuations',{s:solve(x) for s,x in panel.items()})
