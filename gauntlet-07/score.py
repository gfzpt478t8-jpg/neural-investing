"""Signal construction. Use only inputs dated on or before December 20."""
from collections import defaultdict
from datetime import date
from statistics import median,mean
import numpy as np
from scipy.stats import rankdata
import json
from pathlib import Path
def read(n):
    return json.loads(Path(n+'.json').read_text())
def save(n,d):
    Path(n+'.json').write_text(json.dumps(d,allow_nan=False,indent=1,default=lambda v:v.item()))
def valuation(m,G,M,T,H,W,R):
    s=1.;ev=0.
    for i in range(1,11):
        growth=G if i<=3 else .025+(G-.025)*2**(-(i-3)/H)
        delta=s*growth;s=s+delta
        op=s*(m+(M-m)*i/3 if i<3 else M)
        ev+=(op-.23*np.maximum(0,op)-np.maximum(delta,0)/T)/(1+W)**i
    return ev+s*1.025*np.maximum(0,M)*.77*(1-.025/R)/(W-.025)/(1+W)**10
def solve(r,move):
    lo,hi=-.5,1.
    def f(t):
        return valuation(r['m'],r['gHat'],t,1.5,3,r['w']+move,.10)-r['ev']/r['s']
    while f(hi)<0:hi*=2
    while f(lo)>0:lo*=2
    for _ in range(45):
        t=(lo+hi)/2
        if f(t)>0:hi=t
        else:lo=t
    return (lo+hi)/2
def ric(v):
    if any(v[k]is None for k in ('sales','ebit','equity','debt','cash')) or v['sales']<=0:return None
    ic=v['equity']+v['debt']-v['cash']
    if ic<=.05*v['sales']:return None
    return (ic,.77*v['ebit']/ic)
def features(r,history):
    cut=str(r['y'])+'-12-20'
    assert r['filed']<=cut and r['date']<=cut
    ls=sorted([v for v in history if v['filed']<=cut and int(v['end'][:4])>=r['y']-5],key=lambda v:v['end'])[-5:]
    if ls and (date.fromisoformat(cut)-date.fromisoformat(ls[-1]['end'])).days>550:ls=[]
    def med(xs,least=2):return median(xs)if len(xs)>=least else None
    recent=ls[-3:]
    margins=[x['ebit']/x['sales']for x in recent if x['ebit']!=None and (x['sales']or 0)>0]
    gross=[x['gross']/x['sales']for x in ls if x['gross']!=None and (x['sales']or 0)>0]
    roic=med([z[1] for x in recent if (z:=ric(x))])
    convert=[]
    for x in recent:
        if x['ebit']==None or x['capex']==None or x['cfo']==None:continue
        f=x['cfo']-abs(x['capex'])
        if x['ebit']>0:convert.append(f/x['ebit'])
        elif f<=0:convert.append(-1.)
    grossFloor=min(gross)-median(gross) if len(gross)>=3 else None
    trend=incr=deleverage=None
    if ls:
        end=ls[-1];past=next((x for x in ls if abs((date.fromisoformat(end['end'])-date.fromisoformat(x['end'])).days-1095)<=45),None)
        if past:
            if all(x['cash']!=None and x['debt']!=None and (x['sales']or 0)>0 for x in [past,end]):
                deleverage=(past['debt']-past['cash'])/past['sales']-(end['debt']-end['cash'])/end['sales']
            if (a:=ric(past)) and (b:=ric(end)):
                trend=b[1]-a[1]
                if b[0]-a[0]>.06*past['sales']:incr=.77*(end['ebit']-past['ebit'])/(b[0]-a[0])
    base=med(margins);delta=r['m']-base if base!=None else None
    forecast=(base+r['m'])/2 if base!=None else r['m']
    assert abs(r['need']-solve(r,0))<1e-8
    return dict(roic=roic,incremental=incr,conversion=med(convert),grossFloor=grossFloor,delta=delta,
        trend=trend,deleveraging=deleverage,forecast=forecast,marginGap=forecast-r['need'],gapDown=forecast-solve(r,-.015),
        gapUp=forecast-solve(r,.015),lowDebt=-r['net']/r['cap'],annual=[x['accn']for x in ls])
qualityKeys=['roic','incremental','conversion','grossFloor']
safetyKeys=['delta','trend','deleveraging']
def percentile(ls,k):
    idx=[i for i,r in enumerate(ls) if r[k]!=None];vec=np.full(len(ls),.5)
    if idx:vec[idx]=(rankdata([ls[i][k]for i in idx])-.5)/len(idx)
    return vec
def order(ls,k):
    return sorted(ls,key=lambda r:(-r[k],-r['scoreTie'] if k=='score' else 0,r['key']))
def rank(ls):
    assert len({r['cik']for r in ls})==len(ls)
    ranks={k:percentile(ls,k)for k in qualityKeys+safetyKeys+['lowDebt','marginGap','gapDown','gapUp']}
    for i,r in enumerate(ls):
        a,b=[sum(r[k]!=None for k in group) for group in [qualityKeys,safetyKeys]]
        q=mean(ranks[k][i]for k in qualityKeys);d=median(ranks[k][i]for k in safetyKeys)
        z=ranks['lowDebt'][i];e=ranks['marginGap'][i]
        r.update(business=q,durability=d,health=(q+d)/2,combined=(z+q+d+e)/4,
           exDebt=(q+d+e)/3,noGap=(z+q+d)/3,warning=bool(b>=2 and (q+d)<1),
           countQ=a,countD=b,easier=(z+q+d+ranks['gapDown'][i])/4,tighter=(z+q+d+ranks['gapUp'][i])/4)
    for k,target in [('value','cheap'),('marginGap','optimistic')]:
        ids={v['key'] for v in order(ls,k)[:len(ls)//3]}
        for v in ls:v[target]=v['key']in ids
def run():
    data=read('frozen/securities')+read('additional')
    book=defaultdict(list);groups=defaultdict(list)
    for v in read('quality/annual'):book[v['cik']].append(v)
    for r in data:
        r.update(features(r,book[r['cik']]))
        groups[(r['group'],r['year'])].append(r)
    for ls in groups.values():rank(ls)
    save('scores',data)
    print(len(data),len(groups),'portfolios')
if __name__=='__main__':run()
