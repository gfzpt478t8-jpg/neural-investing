"""Recompute the 2021 cohort using only stored observations and policy."""
import json
from datetime import date, datetime, timedelta, timezone
from math import fsum, isclose
from pathlib import Path
from statistics import mean

BASE = Path(__file__).resolve().parent
def read(name):
    return json.loads((BASE / (name + '.json')).read_text())

policy, protocol = read('policy'), read('protocol')
cut = policy['date']
ids, facts, prior = read('ids'), read('edgar'), read('prior')
book, quotes = read('balances'), read('price/raw_prices')
universe = set(ids)
eligible = universe - policy['excluded'].keys()
def check(ok, label):
    if not ok:
        raise ValueError(label)

def close(x,y):
    return isclose(x,y,rel_tol=1e-10,abs_tol=1e-8)

def shifted(s,n):
    return str(int(s[:4])+n)+s[4:]

def quote(item):
    if 'yahoo' in item:
        y = item['yahoo']
        check(y['currency']=='USD', 'currency')
        d = datetime.fromtimestamp(y['utc'],timezone.utc).date()
        p = round(y['quote_close']*y['split_multiple'],2)
    if 'sec' in item:
        row = item['sec']['row'].split('|')
        day = date.fromisoformat(row[0])-timedelta(days=1)
        if 'yahoo' in item:
            check(d==day and close(p,float(row[-1])), 'price disagreement')
        d,p = day,float(row[-1])
    check('2021-12-29'<=str(d)<=cut and p>0, 'signal close')
    return str(d),p

def triple(k,metric,asof):
    rows = [r for r in facts[k][metric] if r['filed']<=asof]
    current = max(rows,key=lambda r:(r['end'],r['days']))
    start,end = current['start'],current['end']
    past = shifted(start,-1)
    fy = str(date.fromisoformat(start)-timedelta(days=1))
    by_dates = {(r['start'],r['end']):r for r in rows}
    year = by_dates.get((past,fy))
    if year is None:
        p = prior[k]
        check(p['end']==fy and '/'+str(ids[k])+'/' in p['url'], k+' historical issuer')
        year = dict(value=p[metric],filed=p['filed'],end=p['end'],url=p['url'])
    return [year,current,by_dates[past,shifted(end,-1)]]

def provenance(parts,asof):
    for r in parts:
        check(r['end']<=r['filed']<=asof,'filing date')
        if 'start' in r:
            check((date.fromisoformat(r['end'])-date.fromisoformat(r['start'])).days+1==r['days'],'period length')

def ttm(parts):
    a,b,c = [r['value'] for r in parts]
    return a+(b-c)

def rebuild(k):
    s,e = (triple(k,m,cut) for m in ['sales','ebit'])
    provenance(s+e,cut)
    b = book[k]
    check(s[1]['accn'].replace('-','') in b['url'] and '/'+str(ids[k])+'/' in b['url'],k+' balance accession')
    check([i['end'] for i in s]==[i['end'] for i in e], k+' EBIT alignment')
    shares = sum(b['cover_shares'])/1e6
    net = b['minority']+fsum(b['debt'])-fsum(b['cash_investments'])
    d,p = quote(quotes[k])
    yoy = s[1]['value']/s[2]['value']-1
    g = min(.35,max(-.10,(yoy+.05)/2))
    margin,turn = policy.get(k,policy['software'])
    return dict(period=s[1]['end'],filed=s[1]['filed'],price=p,date=d,shares=shares,
                cap=p*shares,net=net,ev=p*shares+net,sales=ttm(s),m0=ttm(e)/ttm(s),
                yoy=yoy,g=g,margin=margin,turn=turn,pieces=dict(sales=s,ebit=e))

def annual_comparison(k,r):
    a = r['pieces']['sales'][0]
    history = [v for v in facts[k]['sales'] if v['filed']<=cut and v['days']>=360
               and v['end']==shifted(a['end'],-2)]
    trend = (a['value']/history[0]['value'])**.5-1 if history else None
    outcome = triple(k,'sales','2022-12-31')
    provenance(outcome,'2022-12-31')
    check(outcome[1]['end']==shifted(r['period'],1), k+' one year window')
    return dict(trend=trend,realized=ttm(outcome)/r['sales']-1)

def forecast(r,g,m,w=.10):
    check(w>.025 and r['turn']>0,'discount or turnover')
    sales = r['sales']
    flows = []
    for t in range(1,11):
        growth = g+max(t-5,0)*(.025-g)/5
        margin = m+max(5-t,0)*(r['m0']-m)/5
        investment = sales*max(0,growth)/r['turn']
        sales *= 1+growth
        profit = sales*margin
        tax = max(profit,0)*.23
        cash = profit-tax-investment
        flows.append(dict(year=t,g=growth,sales=sales,margin=margin,ebit=profit,tax=tax,
                          nopat=profit-tax,reinvestment=investment,fcff=cash,pv=cash/(1+w)**t))
    terminal = (profit-tax)*1.025*(1-.025/.12)/(w-.025)/(1+w)**10
    return fsum(x['pv'] for x in flows)+terminal,terminal,flows

# Split the growth range where positive reinvestment switches on or off.
# On each interval the discounted residual is a polynomial of degree at most nine.
def growth_polynomial(r,mid):
    sales = [r['sales']/r['cap']]
    result = [-r['ev']/r['cap']]+[0.]*10
    for t in range(1,11):
        a = min(1,(10-t)/5)
        b = .025*(1-a)
        m = r['m0']*max(0,1-t/5)+r['margin']*min(1,t/5)
        previous = sales+[0.]
        sales = [u*(1+b)+v*a for u,v in zip(previous,[0.]+sales)]
        for i,v in enumerate(sales):
            inv = (v-previous[i])/r['turn'] if mid*a+b>0 else 0
            result[i] += (v*min(m,.77*m)-inv)/1.1**t
            if t==10:
                result[i] += v*.77*m*1.025*(1-.025/.12)/.075/1.1**10
    return result[:-1]

def roots(c,lo,hi):
    if len(c)==1:
        return []
    def evaluate(x):
        return fsum(y*x**i for i,y in enumerate(c))
    knots = [lo]+roots([i*c[i] for i in range(1,len(c))],lo,hi)+[hi]
    out = [x for x in knots if abs(evaluate(x))<1e-12]
    for a,b in zip(knots,knots[1:]):
        if evaluate(a)*evaluate(b)>=0:
            continue
        for _ in range(60):
            mid = (a+b)/2
            if evaluate(a)*evaluate(mid)<=0:
                b = mid
            else:
                a = mid
        out.append((a+b)/2)
    return sorted(out)

def solve(r):
    knots = [-.2,-.1,-.0375,-1/60,-.00625,0.,1.]
    gs = sorted({round(x,13) for a,b in zip(knots,knots[1:])
                 for x in roots(growth_polynomial(r,(a+b)/2),a,b)})
    # Tax kinks divide the margin range into linear segments.
    ms = []
    points = sorted({0.,.80}|{x for i in range(1,5) if 0<(x:=-r['m0']*(5-i)/i)<.8})
    for a,b in zip(points,points[1:]):
        u,v = (forecast(r,r['g'],x)[0]-r['ev'] for x in (a,b))
        if u<=0<=v:
            ms.append(a-u*(b-a)/(v-u))
    return gs,sorted(set(ms))

def results():
    obs,events = read('ret/observations'),read('events/events')
    check(not obs.keys() & events.keys() and obs.keys()|events.keys()==universe|{'SPY'},'outcome coverage')
    a,b = {},{}
    for k,item in obs.items():
        p = item['adjusted_usd']
        a[k] = p['2022-12-30']/p['2021-12-31']
        b[k] = p['2025-12-31']/p['2021-12-31']
    for k,item in events.items():
        check('2022-12-30'<item['event_date']<='2025-12-31',k+' effective date')
        a[k] = item['end2022']/item['entry']
        b[k] = (item['common_mtm']+item['right_mtm']+item['cash'])/item['reverse_split']/item['entry']
    return a,b

def compute():
    model = {k:rebuild(k) for k in sorted(eligible)}
    solution = {k:solve(r) for k,r in model.items()}
    forecasts = {k:forecast(r,r['g'],r['margin']) for k,r in model.items()}
    scores = {k:(forecasts[k][0]-r['ev'])/r['cap'] for k,r in model.items()}
    sales = {k:r['sales']/r['cap'] for k,r in model.items()}
    ranks = [sorted(x,key=x.get,reverse=True) for x in [scores,sales]]
    annual = {k:annual_comparison(k,r) for k,r in model.items()}
    return model,solution,forecasts,scores,ranks,annual,results()

# The lead completed this comparison after the independent implementation above.
def audit():
    model,solution,forecasts,scores,ranks,annual,(yr,four)=compute()
    warrants=read('ret/observations')['OPEN']['warrants']
    four['OPEN']=(round(read('ret/observations')['OPEN']['adjusted_usd']['2025-12-31'],2)+sum(warrants['closing_usd'].values())/30)/round(read('ret/observations')['OPEN']['adjusted_usd']['2021-12-31'],2)
    p,v,t,f=(read(n) for n in ('panel','valuations','study','future'))
    residual=[];n=0;cells=0
    for s,r in model.items():
        for key in ('cap','price','net','ev','shares','m0','yoy','sales','g','margin','turn'):
            check(close(r[key],p[s][key]),(s,key))
        check(close(annual[s]['realized'],f[s]['realized']),s+' annual')
        check(close(forecasts[s][0],v[s]['base']['ev']) and close(forecasts[s][1],v[s]['base']['terminal']),s+' flow')
        for j,flow in enumerate(forecasts[s][2]):
            for key in ['sales','ebit','nopat','fcff']:
                check(close(flow[key],v[s]['base']['flows'][j][key]),s+' bridge');cells+=1
        for key,sol in zip(['g','m'],solution[s]):
            stored=v[s]['roots']['10'][key]
            check(len(sol)==len(stored) and all(close(a,b) for a,b in zip(sol,stored)),(s,key,sol,stored))
            n+=len(sol)
        for rate,y in v[s]['roots'].items():
            for a,b in [(g,r['margin']) for g in y['g']]+[(r['g'],m)for m in y['m']]:
                residual.append(abs(forecast(r,a,b,float(rate)/100)[0]-r['ev'])/r['cap'])
    check(max(residual)<1e-4,'root residual')
    portfolios={'Full':universe,'Eligible':eligible,'Sales':ranks[1][:5],'DCF':ranks[0][:5],'SPY':['SPY']}
    errs=[]
    for name,picks in portfolios.items():
        y=t['results'][name]
        check(set(y['members'])==set(picks),name)
        for bps in [0,10,50]:
            for key,factors in [('year',yr),('total',four)]:
                capital=10000/(10000+bps)
                gross=mean(factors[s]*capital for s in picks)
                actual=gross-gross*bps/10000-1
                if abs(actual-y["fees"][str(bps)][key])>1e-10:print(name,bps,key,actual,y["fees"][str(bps)][key])
                errs.append(abs(actual-y['fees'][str(bps)][key]))
    check(max(errs)<1e-10,'fee or outcomes')
    controls=[]
    for fn in (lambda:provenance([{'end':'2021-10-31','filed':'2022-01-03'}],cut),lambda:forecast(r,.1,.2,.025),
               lambda:check(abs(forecast(model['META'],solution['META'][0][0]+.02,model['META']['margin'])[0]/model['META']['ev']-1)<1e-4,'perturbed growth'),
               lambda:check(universe-{'ME'}==set(yr)-{'SPY'},'dropped failure')):
        try:fn()
        except ValueError as ex:controls.append(str(ex))
    check(len(controls)==4,'weak controls')
    report=dict(method='Independent reconstruction, polynomial growth roots at 10%, linear tax intervals for margin. Lead completed comparator and included warrant distribution. No completed blind review.',issuers=len(universe),eligible=len(model),flow_fields=cells,base_roots=n,all_root_checks=len(residual),worst_equity_relative_error=max(residual),portfolio_checks=len(errs),max_return_error=max(errs),detected_controls=controls)
    print(report)
    (BASE/'audit.json').write_text(json.dumps(report,indent=2))
if __name__=='__main__':audit()
