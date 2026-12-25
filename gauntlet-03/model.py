"""USD millions, annual rates in decimals. No forward observations enter valuation."""
from math import isfinite
def clip(x,l,h):return max(l,min(h,x))
def enterprise(g:float,m:float,target:float,w:float)->float:
    s=1.;v=0.
    for year,r in enumerate([g,g,g,(g+.025)/2,.025],1):
        prev=s;s*=1+r
        op=s*(m+(target-m)*year/5)
        v+=(op-.23*max(0,op)-max(s-prev,0)/2)/(1+w)**year
    return v+s*1.025*target*.77*(1-.025/.12)/(w-.025)/(1+w)**5
def solve(ev,m,target,w):
    def f(g):return enterprise(g,m,target,w)-ev
    xs=[i/100 for i in range(-50,151)]
    vals=list(map(f,xs))
    roots=[x for x,v in zip(xs,vals) if v==0]
    for i,(a,b) in enumerate(zip(vals,vals[1:])):
        if a*b>=0:continue
        lo,hi=xs[i:i+2]
        for j in range(50):
            mid=(lo+hi)/2
            if f(mid)*a>0:lo=mid
            else:hi=mid
        roots.append((lo+hi)/2)
    if len(roots)==1:return roots[0],'exact'
    if not roots and all(a<=b for a,b in zip(vals,vals[1:])):
        if max(vals)<0:return xs[-1],'above'
        if min(vals)>0:return xs[0],'below'
    return None,'ambiguous'
def exclude(t,x,p):
    if t in 'AABA LBRDK EEM IVV BN BAM C SYF UNH ELV GS JPM TRV AXP'.split():return 'Financial, fund or investment holding'
    if t in 'BABA BIDU JD PDD SHOP SE TSM CRH OVV'.split():return 'Foreign reporting or ADR'
    if not p['price']:return 'No quote'
    for k in ['sales','prior_sales','ebit','shares']:
        if x[k] is None or k!='ebit' and x[k]<=0:return 'Missing or invalid '+k.replace('_',' ')
    return ''
def value(x,p,w=.10):
    t=x['ticker'];reason=exclude(t,x,p)
    if reason:return dict(reason=reason)
    s=x['sales'];m=x['ebit']/s;growth=s/x['prior_sales']-1
    cap=x['shares']*p['price']
    debt=(x['debt'] or 0)+(x['minority'] or 0)-(x['cash'] or 0)
    ev=cap+debt
    base=clip(.5*(growth+.05),-.1,.35)
    target=clip((clip(m,-.1,.45)+.18)/2,.06,.35)
    g,flag=solve(ev/s,m,target,w)
    r=dict(m=m,target=target,base=base,growth=growth,cap=cap,debtNet=debt,ev=ev,implied=g,root=flag,yld=s/cap)
    if g is None:return dict(**r,reason='No unique admissible root')
    err=abs(enterprise(g,m,target,w)*s-ev)/cap
    assert isfinite(err) and (flag!='exact' or err<1e-4)
    return dict(**r,reason='',gap=base-g,err=err if flag=='exact' else None)
