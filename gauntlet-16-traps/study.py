from statistics import mean
from math import log,ceil
from engine import *
from exclusions import save,P
import json

def stats(rs):
    if not rs:return None
    gains=[x for x in rs if x>0]
    losses=[-x for x in rs if x<0]
    n=sum(x<=cfg['severe'] for x in rs)
    return dict(n=len(rs),net=mean(rs),severe=n,rate=n/len(rs),hit=len(gains)/len(rs),
                payoff=mean(gains)/mean(losses) if gains and losses else None)

def test(basket,bps,omit=None):
    selected=[r for r in basket if retain(r,omit)]
    rejected=[r for r in basket if not retain(r,omit)]
    def net(r):return r['factor']*(1-bps/10000)**2-1
    base,kept,cut=[stats(list(map(net,g)))for g in (basket,selected,rejected)]
    pairs=[]
    used=set()
    for _,a,b in sorted((abs(log(a['bp']/b['bp'])),a['ticker'],b['ticker']) for a in selected for b in rejected):
        if a in used or b in used:continue
        pairs.append((a,b))
        used.update((a,b))
    by={r['ticker']:net(r) for r in basket}
    edge=mean(by[a]-by[b] for a,b in pairs) if pairs else None
    reduction=1-kept['rate']/base['rate'] if kept and base['rate'] else None
    excess=kept['net']-base['net'] if kept else None
    enough=bool(kept and base['severe']>=5 and len(pairs)>=5 and base['payoff'] and kept['payoff'])
    passed=enough and excess>0 and reduction>=cfg['reduction'] and edge>0 and kept['payoff']>base['payoff']
    return dict(base=base,kept=kept,rejected=cut,pairs=pairs,matchedExcess=edge,excess=excess,
                relativeReduction=reduction,sufficient=enough,passed=passed)

def run():
    report={}
    detail={}
    earlier=set()
    for i,w in enumerate(cfg['windows']):
        for mode in ['strict','market','raw','asFiled']+(['first','anchored'] if i else ['splitAudit']):
            rows=universe(w,mode)
            if mode=='first':rows=[r for r in rows if r['cik'] not in earlier]
            if mode=='strict' and not i:earlier.update(r['cik'] for r in rows)
            basket=rows[:ceil(len(rows)/3)]
            label=w[0][:4]+'-'+mode
            for r in rows:
                q=quotes['quotes'][r['ticker']]
                assert w[3] in q
                r.update(factor=q[w[3]][1]/q[w[2]][1],value=r in basket,keep=retain(r))
            detail[label]=rows
            base,stress=[test(basket,bps) for bps in cfg['costBps']]
            core=test(basket,cfg['costBps'][0],'coreOnly')
            report[label]=dict(eligible=len(rows),base=base,stress=stress,core=core,
                               passed=base['passed'] and stress['passed'])
            if mode=='strict':
                report[label]['omitExcess']={k:test(basket,10,k)['excess'] for k in rows[0]['core']|rows[0]['extra']}
                report[label]['observed']={k:sum((r['core']|r['extra'])[k] is not None for r in basket) for k in rows[0]['core']|rows[0]['extra']}
            print(label,len(rows),*[None if not s else (s['n'],round(s['net']*100,2),s['severe'],round(s['payoff'] or 0,2))for s in (base['base'],base['kept'])],base['matchedExcess'],base['passed'])
    save('audit.json.gz',detail)
    summary=dict(passGate=all(report[w[0][:4]+'-strict']['passed'] for w in cfg['windows']),tests=report)
    (P/'results.json').write_text(json.dumps(summary,indent=2,sort_keys=True,allow_nan=False)+'\n')

if __name__=='__main__':run()
