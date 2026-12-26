"""Reconcile G10 gross between-industry P&L with directly ranked industries."""
from math import ceil
from collections import defaultdict
from statistics import mean
from panel import read
from metrics import stats,spread,weights
import numpy as np

def reconcile(signal='gap'):
    rows=[r for r in read('audit.json.gz') if not r['virgin']]
    annual=[]
    for y in range(2014,2025):
        a=sorted((r for r in rows if r['y']==y),key=lambda r:(r[signal],r['cik']))
        k=ceil(len(a)/10)
        grp=defaultdict(list)
        for i,r in enumerate(a):
            grp[r['industry']].append((r['factor'],(int(i>=len(a)-k)-int(i<k))/k))
        # Decompose vs same annual equal-company market so parts are self-financing.
        market=mean(r['factor'] for r in a)
        parts=defaultdict(float)
        for v in grp.values():
            weight=sum(w for _,w in v)
            parts['small' if len(v)<3 else 'large']+=weight*(mean(f for f,_ in v)-market)
        # Keep the eligible industry set fixed, changing one weighting decision at a time.
        eligible=[r for r in a if len(grp[r['industry']])>=3]
        count=ceil(len(eligible)/10)
        d=[]
        for sic,v in grp.items():
            if len(v)<3:continue
            def side(records):
                return sum(r['industry']==sic for r in records)
            net=side(eligible[-count:])-side(eligible[:count])
            d.append(dict(count=net,breadth=net/len(v),factor=mean(f for f,_ in v)))
        w=np.array([r['count'] for r in d],float)
        w/=w.clip(0).sum()
        f=np.array([r['factor'] for r in d])
        annual.append(dict(year=y+1,counts=spread(w,f),ranked=spread(weights(d,'count'),f),
                           breadth=spread(weights(d,'breadth'),f),small=parts['small'],large=parts['large'],gross=sum(parts.values())))
    summary={k:stats([r[k] for r in annual]) for k in ('gross','small','large','counts','ranked','breadth')}
    if signal=='gap': assert abs(summary['gross']['avg']-.058908835938119436)<1e-10
    return dict(annual=annual,summary=summary)
