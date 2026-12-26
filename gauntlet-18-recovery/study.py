from collections import defaultdict,Counter
from math import ceil
from statistics import mean
from inputs import cfg,read,save

def score(r,k):
    signals=r['signals']
    keys=signals if k=='all' else [k]
    return sum(.5 if signals[key] is None else int(signals[key]) for key in keys)

def weights(values):
    n=ceil(len(values)/3)
    cut=sorted(values,reverse=True)[n-1]
    tie=(n-sum(v>cut for v in values))/values.count(cut)
    return [1 if v>cut else tie if v==cut else 0 for v in values]

def weighted(pairs):
    pairs=[(v,w) for v,w in pairs if v is not None and w]
    if pairs:return sum(v*w for v,w in pairs)/sum(w for _,w in pairs)

def auc(positive,negative):
    p,n=Counter(positive),Counter(negative)
    if p and n:
        return sum(a*b*((x>y)+.5*(x==y)) for x,a in p.items() for y,b in n.items())/(p.total()*n.total())

def evaluate(rows,bps=10,k='all'):
    cohorts=defaultdict(list)
    for r in rows:cohorts[r['group'],r['y']].append(r)
    panel=[]
    matched=defaultdict(list)
    for key,g in cohorts.items():
        w=weights([score(r,k) for r in g])
        for r,v in zip(g,w):
            net=r['factor']*(1-bps/10000)**2-1
            band=(*key,min(3,len(r['risk'])))
            matched[band].append(net)
            panel.append((r,net,v,band))
    def portfolio(selected):
        annual=defaultdict(list)
        profits,losses,hits,op,edge=[],[],[],[],defaultdict(list)
        for r,x,v,band in panel:
            y=r['y']
            w=v if selected else 1
            annual[y].append((x,w))
            edge[y].append((x-mean(matched[band]),w))
            hits.append((x>0,w))
            op.append((r['improve'],w))
            if x>0:profits.append((x,w))
            if x<0:losses.append((-x,w))
        gain,loss=weighted(profits),weighted(losses)
        returns={y:weighted(p) for y,p in annual.items()}
        return dict(n=round(sum(w for _,w in hits)),net=mean(returns.values()),annual=returns,hit=weighted(hits),
            payoff=gain/loss if gain and loss else None,marginUp=weighted(op),
            matched=mean(weighted(p)for p in edge.values()))
    a,b=portfolio(False),portfolio(True)
    pos=[r for r,x,_,_ in panel if x>=cfg['winner']]
    neg=[r for r,x,_,_ in panel if x<=cfg['loss']]
    def ranks(g):return [score(r,k) for r in g]
    return dict(base=a,selected=b,excess=b['net']-a['net'],winners=len(pos),losses=len(neg),
        winnerCIKs=len({r['cik']for r in pos}),lossCIKs=len({r['cik']for r in neg}),
        auc=auc(ranks(pos),ranks(neg)),marginAuc=auc(ranks([r for r in rows if r['improve'] is True]),
        ranks([r for r in rows if r['improve'] is False])),marginKnown=sum(r['improve'] is not None for r in rows))

def passed(t):
    return t['excess']>0 and t['selected']['matched']>0 and t['selected']['payoff']>t['base']['payoff'] and t['auc']>.5

def run():
    data=read('audit.json.gz')
    valid=[r for r in data if r['group']!='reference']
    out={'reference':evaluate([r for r in data if r['group']=='reference'])}
    for bps in cfg['bps']:
        summary=evaluate(valid,bps)
        groups={g:evaluate([r for r in valid if r['group']==g],bps) for g in ('company','period','joint')}
        ok=min(summary['winnerCIKs'],summary['lossCIKs'])>=100 and all(passed(t) for t in groups.values())
        out[bps]=dict(validation=summary,holdouts=groups,passed=ok)
    former={r['cik'] for r in data if r['y']<2017}
    out['checks']={k:evaluate(g)for k,g in {
        'newLater':[r for r in valid if r['y']>=2017 and r['cik'] not in former],
        'noCheap17':[r for r in valid if not r['prior']],
        'owners':[r for r in valid if r['owners']],
        'clean':[r for r in valid if not(r['unitRisk'] or r['gap'] or r['ticker']=='SIBN')],
        'newWindow':[r for r in valid if r['y']==2019]}.items()}
    out['single']={k:evaluate(valid,k=k)for k in cfg['signals']}
    out['passGate']=all(out[b]['passed'] for b in cfg['bps'])
    save('results.json',{str(k):v for k,v in out.items()})
    for k,t in [('combined',out[10]['validation']),*out[10]['holdouts'].items(),*out['single'].items(),*out['checks'].items()]:
        print(k,t['base']['n'],t['lossCIKs'],t['winnerCIKs'],*[round(n,4)for n in (t['excess'],t['selected']['matched'],t['base']['payoff'],t['selected']['payoff'],t['auc'],t['marginAuc'])])
if __name__=='__main__':run()
