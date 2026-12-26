"""Use only public index deletions for the event portfolio. Later sales evidence is diagnostic."""
from signals import load
from statistics import mean
import json

def event(q):
    d=load('events.json')['IJR']
    names=[k for k,v in d['positions'].items() if not v['priorMarket'] and not v['g12Universe']]
    explicit=[k for k in names if d['positions'][k]['explicitDisposition']]
    clean=[k for k in explicit if not d['positions'][k]['priorForecast']]
    out={}
    for label,group in [('deletions',names),('confirmed',explicit),('forecastClean',clean)]:
        out[label]={}
        for a,b in [('2026-09-21','2026-10-21'),('2026-09-21','2026-12-21'),('2026-12-21','2026-12-24')]:
            def factor(t):return q[t][b][1]/q[t][a][1]
            f={k:factor(k) for k in group if a in q[k] and b in q[k]}
            if not f:continue
            base=factor('IJR')
            out[label][a+'/'+b]=dict(gross=f,index=base,net=.999*mean(f.values())-1.001*base-.002,
                 wins=sum(.999*x>1.001*base+.002 for x in f.values()))
    return out

if __name__=='__main__':
    json.dump(event(load('quotes2026.json')),open('event-results.json','w'),allow_nan=False,indent=2)
