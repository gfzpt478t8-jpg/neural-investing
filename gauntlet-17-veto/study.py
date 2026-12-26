from collections import defaultdict,Counter
from statistics import mean
from math import ceil
from localdata import cfg,read,save
from random import Random

def reject(r,rule):
    f=r['flags']
    if rule=='any':return any(f.values())
    if rule=='two':return sum(x is True for x in f.values())>=2
    if rule.startswith('omit_'):return any(x for k,x in f.items() if k!=rule[5:])
    return bool(f[rule])

def costed(r,bps):
    return r['factor']*(1-bps/10000)**2-1

def stats(rows,bps):
    if not rows:return None
    years=defaultdict(list)
    severe=[]
    gains=[]
    losses=[]
    for r in rows:
        v=costed(r,bps)
        years[r['y']].append(v)
        if v<=cfg['loss']:severe.append(r['cik'])
        if v>0:gains.append(v)
        if v<0:losses.append(-v)
    return dict(n=len(rows),issuers=len(set(r['cik'] for r in rows)),severe=len(severe),
                severeIssuers=len(set(severe)),rate=len(severe)/len(rows),
                net=mean(mean(g) for g in years.values()),hit=len(gains)/len(rows),
                payoff=mean(gains)/mean(losses) if gains and losses else None)

def test(rows,rule='any',bps=10):
    retained=[r for r in rows if not reject(r,rule)]
    removed=[r for r in rows if reject(r,rule)]
    a,b,c=(stats(g,bps) for g in (rows,retained,removed))
    if not a or not b:return dict(base=a,kept=b,removed=c)
    bands=defaultdict(list)
    for r in rows:bands[r['y'],r['band']].append(costed(r,bps))
    by=defaultdict(list)
    for r in retained:by[r['y']].append(costed(r,bps)-mean(bands[r['y'],r['band']]))
    return dict(base=a,kept=b,removed=c,excess=b['net']-a['net'],
                matched=mean(mean(g) for g in by.values()),intercepted=a['severe']-b['severe'],
                reduction=1-b['rate']/a['rate'] if a['rate'] else None)

def select(data,mode):
    selected=[]
    for y in cfg['formation']:
        g=[dict(r) for r in data if r['y']==y]
        if mode=='clean':g=[r for r in g if r['bp']<=100]
        if mode=='scaled':
            for r in g:
                if r['bp']>100:r['bp']/=1000
        g.sort(key=lambda r:(-r['bp'],r['cik']))
        n=ceil(len(g)/3)
        for i,r in enumerate(g[:n]):
            r['band']=i*5//n
            if r['factor'] is not None:selected.append(r)
    return selected

def interval(rows):
    # Resample whole issuer histories within the observed calendar years.
    counts=defaultdict(lambda:[0,0,0,0])
    for r in rows:
        loss=costed(r,10)<=cfg['loss']
        keep=not reject(r,'any')
        v=counts[r['cik']]
        v[0]+=1;v[1]+=loss;v[2]+=keep;v[3]+=keep and loss
    rng=Random(17)
    units=list(counts.values())
    samples=[]
    for _ in range(3000):
        a,b,c,d=map(sum,zip(*rng.choices(units,k=len(units))))
        if b and c:samples.append(1-d*a/(b*c))
    return [sorted(samples)[i]for i in (75,2924)]

def run():
    data=read('audit.json.gz')
    rows=select(data,'original')
    out=dict(variants={mode:test(select(data,mode)) for mode in ('original','clean','scaled')},
             anomalies=[[r['ticker'],r['y'],r['id'],r['bp']] for r in data if r['bp']>100],
             byYear={y:test([r for r in rows if r['y']==y]) for y in cfg['formation']},
             rules={k:test(rows,k) for k in cfg['flags']+['two']+['omit_'+k for k in cfg['flags']]},
             observed={k:sum(r['flags'][k] is not None for r in rows) for k in cfg['flags']},
             rateReductionIssuerBootstrap95=interval(rows))
    out['sensitivity']={k:test([r for r in rows if func(r)]) for k,func in dict(
        noPrior=lambda r:not r['prior'],owner=lambda r:r['owners']>0,
        noGap=lambda r:not r['gap'],complete=lambda r:None not in r['flags'].values()).items()}
    extra=read('supplement.json.gz')
    out['supplement']=dict(early=sum(r['early']for r in extra),observed=stats([dict(r,factor=r['f1']) for r in extra if not r['early']],10))
    out['costs']={}
    for bps in cfg['bps']:
        s=test(rows,bps=bps)
        late=test([r for r in rows if r['y']>=2017],bps=bps)
        passed=(s['base']['severeIssuers']>=cfg['minLossIssuers'] and s['reduction']>=cfg['minReduction']
            and min(s['excess'],s['matched'],late['excess'],late['reduction'])>0 and s['kept']['payoff']>s['base']['payoff'])
        out['costs'][bps]=dict(full=s,late=late,passed=passed)
    out['primary']='original'
    out['qualityCheck']='Separately exclude eight book/price ratios above 100 and rerank, or scale their shares by 1000 and rerank. Neither sensitivity changes the prespecified primary test.'
    out['passGate']=all(s['passed'] for s in out['costs'].values())
    save('results.json',out)
    print(out['variants']['clean'],out['rateReductionIssuerBootstrap95'])
    for k,s in out['rules'].items():print(k,s['intercepted'],round(s['reduction']*100,2),round(s['excess']*100,2))
if __name__=='__main__':run()
