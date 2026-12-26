"""Reproduce the event study offline. Python 3 and scipy."""
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, stdev
from scipy.stats import t

BASE = Path(__file__).resolve().parent
data = json.loads(gzip.decompress((BASE/'events.json.gz').read_bytes()))
ledger = data['events']
sample = [e for e in ledger if e['reason']=='market cap']
idx = data['offsets'].index

def gross(e, ticker, start, end, loss=False):
    a,b = (e['paths'][ticker][idx(i)] for i in (start,end))
    if a is None:
        return None
    if b is None:
        return 0 if loss else None
    return b/a

def spread(e, start, end, matched, loss=False):
    basket = e['controls'] if matched else ['SPY']
    if matched and len(basket)!=5:
        return None
    baseline = [gross(e,x,start,end) for x in basket]
    stock = gross(e,e['label'],start,end,loss)
    if stock is None or None in baseline:
        return None
    # Charge costs only on the deletion trade. Comparators carry no fees.
    net = 0.999/1.001 if start>=0 else 1
    return 100*(stock*net-mean(baseline))

def stats(rows,start,end,matched,loss=False):
    byyear = defaultdict(list)
    for e in rows:
        result = spread(e,start,end,matched,loss)
        if result is not None:
            byyear[e['date'][:4]].append(result)
    values = sum(byyear.values(),[])
    annual = [mean(x) for x in byyear.values()]
    n = len(annual)
    error = float(t.ppf(.975,n-1))*stdev(annual)/n**.5
    p = float(2*t.sf(abs(mean(annual))*n**.5/stdev(annual),n-1))
    return dict(n=len(values),years=n,event_pp=round(mean(values),4),
                p=p,adjusted_p=min(1.,5*p),annual_pp=round(mean(annual),4),positive_years=sum(x>0 for x in annual),
                ci95_pp=[round(mean(annual)+s*error,4) for s in (-1,1)])

def audit(e):
    short = dict(date=e['date'],ticker=e['ticker'])
    if len(e['controls'])<5:
        short['no_match']=True
    missing = {x:[k for k,y in zip(data['offsets'],p) if y is None] for x,p in e['paths'].items() if None in p}
    if missing:
        short['missing_offsets']=missing
    return short

def run():
    weak = [e for e in sample if (v:=spread(e,-21,0,False)) is not None and v<0]
    dated = [e for e in sample if e['dated_notice']]
    tests = {}
    for key,rows,lag,loss in [('main',sample,0,False),('delay',sample,1,False),
                             ('prior_losers',weak,0,False),('dated_url',dated,0,False),
                             ('missing_stock_total_loss',sample,0,True)]:
        tests[key] = {label:{str(h):stats(rows,lag,h+lag,m,loss) for h in (21,63)}
                      for label,m in [('SPY',False),('peers',True)]}
    before = {str(h):stats(sample,-h,0,False) for h in (21,1)}
    passed = all(x['event_pp']<0 for x in before.values()) and all(
        x['event_pp']>0 and (k=='SPY' or (x["ci95_pp"][0]>0 and x["adjusted_p"]<.05))
        for k,r in tests['main'].items() for x in r.values())
    result = dict(counts=Counter(e['reason'] for e in ledger),before_SPY=before,
        tests=tests,passed=passed,prior_losers=len(weak),dated_url=len(dated),
        exceptions=[a for e in sample if len(a:=audit(e))>2],
        bankruptcy_review={e['ticker']:e['entry'] for e in ledger if e['reason']=='bankruptcy'},
        caveats=[
        'All windows in SPY sessions. Figures are cumulative percentage point differences, no annualization.',
        'Five neighbors matched at close use contemporaneous returns. They do not neutralize size, industry or other risks.',
        'Delayed test shifts both endpoints one day with controls fixed. No synthetic purchases for missing starts.',
        'Stress sets missing deletion exits to zero, keeps missing control comparisons unscored. No certified delisting proceeds.',
        'Dated URL is an advance-notice proxy, not verified publication timestamps or a point-in-time archive.',
        'Excludes bankruptcies by reason. SIVB has a stale quote, SBNY no entry and FRC a possible OTC quote. PCG is separate.',
        'Adjusted data and reconstructed memberships can change. Overlap and dependence limit inference. No causal identification.'])
    (BASE/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print('passed',passed,'pre',before)
    for k,r in tests.items():
        print(k,{bm:[(v['n'],v['event_pp'],v['ci95_pp']) for v in m.values()] for bm,m in r.items()})

if __name__=='__main__':
    run()
