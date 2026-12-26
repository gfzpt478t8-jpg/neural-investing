"""Tri-state accounting tests. No prices or subsequent events are inputs."""
from datetime import date
from collections import defaultdict
from statistics import median
from localdata import cfg,read

def roic(x):
    if None in (x['equity'],x['debt'],x['cash'],x['ebit']):return
    capital=x['equity']+x['debt']-x['cash']
    if capital>0:return .75*x['ebit']/capital

def trend(r):
    a,b=r['now'],r['prior']
    if min(a['sales'] or 0,b['sales'] or 0)>0 and None not in (a['ebit'],b['ebit']):
        return a['sales']/b['sales']-1,a['ebit']/a['sales']-b['ebit']/b['sales']

def flags(r,peer):
    a,b=r['now'],r['prior']
    out=dict.fromkeys(cfg['flags'])
    if None not in (a['cfo'],a['capex'],b['cfo'],b['capex']):
        out['burn']=a['cfo']<a['capex'] and b['cfo']<b['capex']
    if a['ebit'] is not None and min(a['weighted'] or 0,b['weighted'] or 0)>0:
        out['dilution']=a['ebit']<0 and a['weighted']>1.05*b['weighted']
    if None not in (a['currentDebt'],a['cash'],a['cfo']):
        out['coverage']=a['currentDebt']>0 and a['currentDebt']>a['cash']+a['cfo']
    x,y=roic(a),roic(b)
    if None not in (x,y):out['roic']=x<.05 and y-x>=.1
    if None not in (a['ni'],a['cfo']) and (a['assets'] or 0)>0:
        out['accrual']=a['ni']>0>a['cfo'] or a['ni']-a['cfo']>.1*a['assets']
    if len(peer)>=5 and min(a['sales'] or 0,b['sales'] or 0)>0:
        out['industry']=a['sales']<b['sales'] and all(median(col)<0 for col in zip(*peer))
    return out

def accounts(y):
    cut=f'{y}-03-31'
    latest={}
    for r in read(f'facts{y}.json.gz'):
        c=r['cik']
        assert r['end']<=r['filed']<=cut
        if (date.fromisoformat(cut)-date.fromisoformat(r['end'])).days>450:continue
        if c not in latest or (r['end'],r['filed'])>(latest[c]['end'],latest[c]['filed']):latest[c]=r
    groups=defaultdict(dict)
    for c,r in latest.items():
        if v:=trend(r):groups[r['industry']][c]=v
    for c,r in latest.items():
        r['flags']=flags(r,[v for i,v in groups[r['industry']].items() if c!=i])
    return latest
