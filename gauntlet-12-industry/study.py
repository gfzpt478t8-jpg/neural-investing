from vintage import assemble,get
import numpy as np
from statistics import median,mean
from collections import defaultdict
from math import ceil
from scipy.stats import rankdata
import json

def group(rows):
    a=defaultdict(list)
    for r in rows:a[r['industry']].append(r)
    return a

def legs(scores):
    w=np.array(scores,float)
    if max(w)<=0:return None
    assert abs(sum(w))<1e-8
    return w/w.clip(0).sum()

def ranked(scores):
    return legs(rankdata(scores)-(len(scores)+1)/2)

def test(rows,key):
    if key=='flow':
        a=[r for r in rows if key in r]
        w=ranked([r[key] for r in a]) if len(a)>1 else None
        units=[[r]for r in a]
    elif key=='cycle':
        units=[u for u in group(rows).values() if len(u)>=3 and sum(key in r for r in u)>=2]
        w=ranked([median(r[key] for r in u if key in r)for u in units]) if len(units)>1 else None
    else:
        units=[u for u in group([r for r in rows if 'naive'in r]).values() if len(u)>=3]
        a=sorted(sum(units,[]),key=lambda r:(r[key],r['cik']))
        k=ceil(len(a)/10)
        w=legs([sum(r in a[-k:] for r in u)-sum(r in a[:k] for r in u) for u in units]) if len(units)>1 else None
    if w is None:return None
    f=np.array([mean(r['factor'] for r in u) for u in units])
    def net(v,c):return float(v@f-c*(2+abs(v)@f))
    weights={r['ticker']:float(v)/len(u) for u,v in zip(units,w) for r in u}
    return dict(n=len(weights),active=sum(abs(x)>1e-10 for x in weights.values()),
                industries=len(group(sum(units,[]))),net=net(w,.001),stress=net(w,.003),
                weights=weights)

def evaluate(rows,key):
    out=test(rows,key)
    if not out:return None
    names=[r for r in rows if r['ticker']in out['weights']]
    leave=[test([r for r in rows if r['industry']!=i],key) for i in group(names)]
    out['omissions']=[v['net'] if v else None for v in leave]
    matched=[r for r in rows if 'mom'in r]
    base=test(matched,key)
    if base:
        comp=test(matched,'mom') if key=='naive' else test([dict(r,**{key:r['mom']}) if key in r else r for r in matched],key)
        if comp:out.update(paired=base['net'],momentum=comp['net'],pairedN=base['n'])
    return out

def coordinated(rows):
    diffs=[]
    for u in group(rows).values():
        high=[r['factor'] for r in u if r.get('votes',0)>=2]
        low=[r['factor'] for r in u if r.get('votes',0)==1]
        if high and low:diffs.append(.999*mean(high)-1.001*mean(low)-.002)
    return dict(groups=len(diffs),spread=mean(diffs) if diffs else None)

def run():
    report={}
    for recent in (False,True):
        rows,missing,info=assemble(recent)
        results={k:evaluate(rows,k) for k in ('naive','gap','cycle','flow')}
        report[str(2026 if recent else 2014)]=dict(rows=len(rows),missing=missing,training=info,
            tests=results,coordinated=coordinated(rows),
            signals=[{k:r[k] for k in ('ticker','factor','industry','cycle','naive','gap','flow','mom','votes') if k in r} for r in rows])
        print(len(rows),coordinated(rows))
        for k,r in results.items():
            print(k,None if not r else {a:round(b,5) for a,b in r.items() if a not in ('weights','omissions')})
            if r:print('Leave out',min((x for x in r['omissions']if x!=None),default=None),r['omissions'].count(None))
    for k in ('naive','cycle','flow'):
        for year in report.values():
            r=year['tests'][k]
            year.setdefault('pass',{})[k]=bool(r and r['stress']>0 and 'paired'in r and r['paired']>r['momentum']
                and all(x is not None and x>0 for x in r['omissions']))
    with open('results.json','w') as f:json.dump(report,f,allow_nan=False,separators=(',',':'),sort_keys=True)
if __name__=='__main__':run()
