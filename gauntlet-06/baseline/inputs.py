"""Restrict financial data to the information set at each cutoff."""
import json
from pathlib import Path
from statistics import median
import numpy as np
from datetime import date
def read(n):return json.loads(Path(n+'.json').read_text())
def save(n,d):Path(n+'.json').write_text(json.dumps(d,allow_nan=False,indent=1))
def clip(x,a,b):return max(a,min(b,x))
def gap(a,b):return (date.fromisoformat(b['end'])-date.fromisoformat(a['end'])).days
def median_or(xs,v):return median(xs) if xs else v
def samples():
    for j,s in enumerate(('primary','dow')):
        for r in read('raw/'+s)['rows']:
            if r.get('root') is not None and r['ev']>0:
                yield j,r
def vintage(y,history,frames):
    cut=f'{y-1}-12-20'
    sectors={r['cik']:r['sector'] for _,r in frames if r['year']<=y}
    panel={c:[]for c in sectors}
    for v in history:
        if v['cik'] in panel and v['filed']<=cut and (v['sales'] or 0)>0 and v['ebit'] is not None:
            panel[v['cik']].append(v)
    changes=[]
    for c,ls in panel.items():
        ls.sort(key=lambda t:t['end'])
        for a in ls:
            for b in ls:
                if 1065<=gap(a,b)<=1125:
                    g=clip((b['sales']/a['sales'])**(1/3)-1,-.35,.65)
                    dm=clip(b['ebit']/b['sales']-a['ebit']/a['sales'],-.3,.3)
                    changes.append((g,dm))
    assert changes
    return panel,sectors,np.asarray(changes)
def ratios(a):
    s=a['sales'];d={'m':a['ebit']/s}
    if all(a[k]!=None for k in ('equity','debt','cash')):
        ic=a['equity']+a['debt']-a['cash']
        if ic>s*.05:d['turn']=clip(s/ic,.25,8)
    if a['prior_shares'] and a['shares']:
        ratio=a['shares']/a['prior_shares']-1
        if abs(ratio)<.4:d['netShares']=ratio
    for k in ['capex','buybacks','dividends','acquisitions','sbc']:
        if a[k]!=None:d[k]=a[k]/s
    return d
def parameters(r,panel,sectors,w):
    c=r['cik'];own=panel[c][-5:];m=r['m'];obs=[ratios(v)for v in own]
    turns=[o['turn']for o in obs if 'turn'in o]
    margins=[o['m']for o in obs]
    growth=[clip(b['sales']/a['sales']-1,-.35,.65)for a,b in zip(own,own[1:])if 340<gap(a,b)<390]
    peers=[ratios(v[-1])for k,v in panel.items() if k!=c and v and sectors[k]==r['sector']]
    pt=[o['turn']for o in peers if 'turn'in o]
    pm=median_or([o['m']for o in peers],.14)
    anchor=median_or(pt,1.5)
    logt=(len(turns)*np.log(median_or(turns,anchor))+2*np.log(anchor))/(len(turns)+2)
    history=median_or(margins,m)
    trend=median_or(growth,.05)
    g=clip(.4*clip(r['growth'],-.3,.6)+.4*trend+.2*.05,-.13,.40)
    mt=clip(.55*clip(m,-.30,.75)+.35*clip(history,-.20,.7)+.1*clip(pm,0,.50),-.10,.65)
    gm=np.std(growth) if len(growth)>1 else .13
    mm=np.std(margins) if len(margins)>1 else .08
    gs=clip(.043+.43*gm+.12*abs(g-.05),.05,.20)
    ms=clip(.023+.61*mm+.075*abs(m-mt),.025,.18)
    ts=clip(.23+(.45*np.std(np.log(turns)) if turns else .28),.24,.6)
    # Incremental NOPAT per dollar of positive incremental capital, multi-year changes only.
    incr=[]
    for i,a in enumerate(own):
        for j in range(i+1,len(own)):
            b=own[j]
            if 690<gap(a,b)<1130 and 'turn'in obs[i] and 'turn'in obs[j]:
                dc=b['sales']/obs[j]['turn']-a['sales']/obs[i]['turn']
                if dc>.06*a['sales']:incr.append(clip(.77*(b['ebit']-a['ebit'])/dc,-.25,.65))
    earn=.77*mt*np.exp(logt)
    marginal=(len(incr)*median_or(incr,earn)+3*earn)/(len(incr)+3)
    half=clip(2.4+5*(marginal-w)-2*mm,1.3,5.)
    roic=clip(.10+.25*(marginal-.1),.065,.24)
    alloc={k:[a[k]for a in obs if k in a]for k in ['netShares','dividends','buybacks','capex','acquisitions','sbc']}
    f=np.array([m,g,mt,logt,half,w,roic,gs,ms,ts])
    return f,dict(annual=[v['accn']for v in own],last=max([v['filed']for v in own],default=None),turnN=len(turns),incrN=len(incr),marginal=marginal,alloc=alloc)
