import numpy as np
def premium(g,r,w,d):
    # Value at year 3 per dollar of normalized NOPAT, above the no-growth perpetuity.
    z=0.;p=1.
    for j in range(12):
        f=np.maximum(0,1-j/d)
        growth=.025+(np.maximum(g,0)-.025)*f
        roi=w+(r-w)*f
        z+=p*growth*(1/w-1/roi)
        p=p*(1+growth)/(1+w)
    return z
def value(m,g,M,k,r,w,d,age,tail=premium):
    sales=(1+g)**age
    v=0.
    for i in range(3):
        added=sales*g
        v-=np.maximum(added,0)*k/(1+w)**i
        sales=sales+added
        op=sales*(m+(M-m)*(i+1)/3)
        v+=(op-.23*np.maximum(0,op))/(1+w)**(i+1)
    return v+np.maximum(0,op)*.77*(1/w+tail(g,r,w,d))/(1+w)**3
