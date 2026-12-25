"""Exploratory survivor-only rolling valuation comparison. Run: python walk.py."""
import json
from datetime import date
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
caps = json.loads((HERE/'caps.json').read_text())
returns = json.loads((HERE/'returns.json').read_text())
years = range(2016,2026)
z = np.random.default_rng(5501).normal(size=(100000,5))
years_out = np.arange(1,6)
discount = .16 / (1.10 ** years_out)
discount[-1] *= 1 + 1.025 / (.10 - .025)

def features(ticker, y):
    cutoff = f"{y-1}-11-30"
    series = json.loads((HERE.parent/'data'/f'{ticker}-revenue.json').read_text())['rows']
    eligible = [r for r in series if r[2] <= cutoff and r[1] <= r[2]]
    rows = sorted(eligible,key=lambda x:x[1])[-3:]
    if len(rows)<3 or (date.fromisoformat(cutoff)-date.fromisoformat(rows[-1][1])).days > 548:
        return {'skip':'missing or stale >548d'}
    for i,r in enumerate(rows):
        if r[4]!='USD' or r[3]<=0 or r[7] or not 350 <= (date.fromisoformat(r[1])-date.fromisoformat(r[0])).days <= 378:
            return {'skip':'unit, flag, value or duration'}
        if i and (date.fromisoformat(r[0])-date.fromisoformat(rows[i-1][1])).days != 1:
            return {'skip':'gap'}
    a,b,c = (r[3] for r in rows)
    capdate,raw = max(x for x in caps[ticker]['market_cap_100k_USD'].items() if x[0]<=cutoff)
    assert capdate >= f'{y-1}-10-25'
    cap = raw*100000
    g = .5*np.log(c/a)
    sigma = np.clip(abs(np.log(c/b)-np.log(b/a))/np.sqrt(2),.04,.22)
    multipliers = np.exp(np.cumsum(.03+(g-.03)*.65**(years_out-1) + sigma*z,axis=1))
    value = c*np.median((multipliers*discount).sum(axis=1))
    return dict(filed=[r[2] for r in rows],accessions=[r[5] for r in rows],
                asof=capdate,cap=cap,g=g,sigma=sigma,sales_to_cap=c/cap,proxy_to_cap=value/cap)

def simulate(choices, fee):
    previous={}
    result=[]
    wealth=1.
    for y,targets in choices.items():
        w={k:1/len(targets) for k in targets}
        # Solve for weights after transaction fees, including sales of old positions.
        net=1.
        for _ in range(10):
            traded=sum(abs(w.get(t,0)*net-previous.get(t,0)) for t in previous.keys()|w.keys())
            net=1-fee*traded
        portfolio={t:q*(1+returns[t]['pct_total_return'][str(y)]/100) for t,q in w.items()}
        gross=sum(portfolio.values())
        previous={t:p/gross for t,p in portfolio.items()}
        after=net*gross*(1-fee if y==2025 else 1)
        wealth*=after
        result.append(dict(year=y,names=targets,notional_per_dollar=traded,
                           exit=(y==2025),net_return=after-1,wealth=wealth))
    return dict(cagr=wealth**(1/len(choices))-1,annual=result)

def run():
    panel={y:{t:features(t,y) for t in caps} for y in years}
    choices={}
    for metric in ('proxy_to_cap','sales_to_cap'):
        choices[metric]={y:sorted((t for t in group if 'skip' not in group[t]),
                                key=lambda t:-group[t][metric])[:3] for y,group in panel.items()}
    choices['equal_weight_10']={y:list(caps) for y in years}
    choices['equal_eligible']={y:[t for t in group if 'skip' not in group[t]] for y,group in panel.items()}
    choices['SPY']={y:['SPY'] for y in years}
    assert all(len(s)==3 for s in choices['proxy_to_cap'].values())
    by_fee={bps:{k:simulate(v,bps/10000) for k,v in choices.items()} for bps in [0,10,50]}
    summaries={bps:{**{k:v['cagr'] for k,v in block.items()},'idle_USD':0} for bps,block in by_fee.items()}
    report=dict(method='November 30 cutoff followed by last December close entry. Last 3 consecutive first-reported USD sales as available, <=548 days stale. Exclude missing rows. 100k paths, median PV proxy, zero net debt. Annual equal-weight top 3. Nominal USD reinvested returns. Costs on each purchase and sale, including entry and final liquidation. Cash earns 0%. No taxes.',
        limits='Selected ten current survivors. Unverified vintage of third-party cap history, not archived point-in-time. Chart timestamps approximate. Secondary returns rounded to 0.01 percentage point. Validation of the reference ranking only. No causal inference or investable claim.',
        eligible_counts={y:len(v) for y,v in choices['equal_eligible'].items()},
        identical_top3_years=sum(set(choices['proxy_to_cap'][y])==set(choices['sales_to_cap'][y]) for y in years),
        cagr_by_fee_bps=summaries)
    print(json.dumps(report,indent=2))
    for f,obj in [('results',report),('scores',panel),('paths',by_fee[10])]:
        (HERE/(f+'.json')).write_text(json.dumps(obj,indent=2))
if __name__=='__main__':
    run()
