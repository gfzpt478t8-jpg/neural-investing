"""Exploratory rolling adjustment. No updates to frozen model or decisions."""
from paths import *
from study import select,crps,mean
def interval_score(q,t):
    l,_,h=q
    return h-l+10*(max(l-t,0)+max(t-h,0))
def run(name):
    rows=read(name)['rows'];frames=list(samples());hist=read('capital/annual')
    yearly=[];allsets=[];changes={}
    for y in range(2020,2026):
        prior=[v for v in rows if v['year']<=y-4 and 'mActual' in v]
        def miss(v):
            a,b,c=v['quantiles'][1];t=v['mActual']
            return abs(t-b)/(c-b if t>b else b-a)
        if len(prior)<20:continue
        mult=sorted(map(miss,prior))[int(np.ceil((len(prior)+1)*.8))-1]
        _,_,pairs=vintage(y,hist,frames)
        ls=[r for r in rows if r['year']==y];modified=[]
        for r in ls:
            G,M,T,H,W,R=drivers(r['params'],pairs,r['seed']);center=r['quantiles'][1][1]
            wide=np.clip(center+mult*(M-center),-1,1)
            spot=r['ev']/r['sales'];ev=valuation(r['m'],G,wide,T,H,W,R)
            p=float(np.mean(ev>spot))
            modified.append(r|dict(p=p,ratio=float(np.median(ev)/spot)))
            q=quant(wide)
            changes[r['key']]=dict(p=p,interval=q)
            if 'mActual' in r:
                t=r['mActual'];base=r['quantiles'][1]
                allsets.append([base[0]<=t<=base[2],q[0]<=t<=q[2],base[2]-base[0],q[2]-q[0],interval_score(base,t),interval_score(q,t),crps(M,t),crps(wide,t)])
        yearly.append(dict(year=y,n=len(prior),mult=mult,original=select(ls)['spread'],adjusted=select(modified)['spread']))
    result=dict(n=len(allsets),details=changes,yearly=yearly,metrics=dict(zip(['cover','newCover','width','newWidth','loss','newLoss','crps','newCRPS'],np.mean(allsets,axis=0).tolist())))
    save(name+'-widen',result)
    print(name,len(allsets),result['metrics'],mean(y['original']for y in yearly),mean(y['adjusted']for y in yearly))
if __name__=='__main__':
    for s in ('primary','dow'):run(s)
