from pathlib import Path
from statistics import median, mean
from collections import defaultdict
import json, gzip
from flow import flows

ROOT=Path(__file__).resolve().parents[2]/'gauntlet-09'

def read(name):
    path=ROOT/name
    return json.loads(gzip.decompress(path.read_bytes()) if name.endswith('.gz') else path.read_text())

def obs(rows, key, minimum=2):
    vals=[r[key] for r in rows if r.get(key) is not None]
    return median(vals) if len(vals)>=minimum else None

def build(minimum=3):
    changes=flows()
    book=read('invest/data.json.gz')
    groups=defaultdict(list)
    rates={y:read(f'api/rate{y}.json') for y in range(2014,2025)}
    for r in read('audit.json.gz'):
        if r['virgin']: continue
        y=r['y']
        rate=rates[y]
        cut=f'{y}-12-20'
        assert max(r['filed'],r['date'],rate['observations'][-1]['date'])<=cut==rate['asOf']
        assert abs(r['w']-.055-rate['observations'][-1]['value']/100)<1e-10
        assert abs(r['M']-r['need']-r['gap'])<1e-9
        r['flow']=changes.get((y,r['cik']))
        if r['needG'] is not None:
            r['growth']=r['G']-r['needG']
        now,prev=[book.get(r[k],{}) for k in ('annual','lag')]
        if all(v.get('capex') is not None for v in (now,prev)):
            assert max(now['filed'],prev['filed'])<=cut
            r['discipline']=(prev['capex']*(1+r['g'])-now['capex'])/r['s']
        groups[y,r['industry']].append(r)
    panel=[]
    history=defaultdict(list)
    for (y,sic),rows in sorted(groups.items()):
        if len(rows)<minimum: continue
        d=dict(y=y+1,sic=sic,n=len(rows),factor=mean(r['factor'] for r in rows),
               exits=mean(r['factor']*r['exit'] for r in rows))
        for key in ('gap','naive','value','mom','growth','discipline','easy','hard'):
            d[key]=obs(rows,key)
        past=history[sic]
        d['relative']=d['value']-median(past) if len(past)>=3 else None
        past.append(d['value'])
        d['flowN']=sum(r['flow'] is not None for r in rows)
        d['flow']=obs(rows,'flow')
        d['singleFlow']=obs(rows,'flow',1)
        # Outcome availability affects forecast diagnostics only.
        for key,p,b,h,o in [('margin','M','m','need','realM'),('sales','G','g','needG','realG')]:
            sample=[r for r in rows if r.get(o) is not None and r[h] is not None]
            d[key+'N']=len(sample)
            if len(sample)<2:continue
            assert all(r['known']<=f'{y+3}-09-30' for r in sample)
            actual,pred,base,hurdle=[obs(sample,k) for k in (o,p,b,h)]
            d[key]=dict(actual=actual,forecast=pred,base=base,hurdle=hurdle,
                        error=abs(pred-actual),simple=abs(base-actual),
                        hit=int((pred-hurdle)*(actual-hurdle)>0),below=int(actual<hurdle))
        panel.append(d)
    return panel
