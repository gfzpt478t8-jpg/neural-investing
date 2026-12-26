"""Accounting-only classifier. No outcome data enters scoring."""
from collections import defaultdict
from datetime import date
from statistics import median
from exclusions import read
from providers import pair

cfg=read('protocol.json')
blocked=read('blocked.json.gz')
quotes=read('quotes.json.gz')
votes=pair(read('providers.json.gz'))
units=read('units.json')
facts=read('facts.json.gz')

def ratio(x,y):
    if x is not None and y is not None and y>0:return x/y

def diff(x,y):
    if None not in (x,y):return x-y

def above(x,y=0):
    if None not in (x,y):return x>y

def metrics(a):
    ic=None
    if None not in (a['equity'],a['debt'],a['cash']):ic=a['equity']+a['debt']-a['cash']
    return dict(roa=ratio(a['ni'],a['assets']),lev=ratio(a['longDebt'],a['assets']),
        liquidity=ratio(a['currentAssets'],a['currentLiabilities']),gm=ratio(a['gross'],a['sales']),
        turn=ratio(a['sales'],a['assets']),gp=ratio(a['gross'],a['assets']),
        margin=ratio(a['ebit'],a['sales']),ic=ic,fcf=diff(a['cfo'],a['capex']))

def changes(r):
    a,b=r['now'],r['prior']
    x,y=metrics(a),metrics(b)
    diluted=ratio(a['weighted'],b['weighted'])
    if diluted is None:diluted=ratio(a['shares'],b['shares'])
    eps=diff(a['ebit'],b['ebit'])
    iroic=ratio(None if eps is None else .75*eps,diff(x['ic'],y['ic']))
    cover=None
    if None not in (a['cash'],a['currentDebt'],a['cfo']):
        cover=a['cash']+a['cfo']>=a['currentDebt']
    first=dict(roa=above(x['roa']),cash=above(a['cfo']),roaUp=above(x['roa'],y['roa']),
        conversion=above(a['cfo'],a['ni']),leverage=above(y['lev'],x['lev']),
        liquidity=above(x['liquidity'],y['liquidity']),noDilution=None if diluted is None else diluted<=1,
        grossMargin=above(x['gm'],y['gm']),turnover=above(x['turn'],y['turn']))
    extra=dict(accruals=above(.05,ratio(diff(a['ni'],a['cfo']),a['assets'])),
        incrementalROIC=above(iroic,.10),debtCoverage=cover,
        sustainableFCF=None if None in (x['fcf'],y['fcf']) else min(x['fcf'],y['fcf'])>0,
        buybackEffective=above(1,diluted) if (a['buybacks'] or 0)>0 else None)
    return first,extra,dict(profitability=x['gp'],relativeMargin=diff(x['margin'],y['margin']))

def universe(window,mode):
    cutoff,mark,entry,exit=window
    latest={}
    for r in facts:
        c,t=r['cik'],r['ticker']
        if c in blocked['cik'] or t in blocked['ticker'] or r['filed']>cutoff:continue
        if mode!='market' and c in blocked['forecast']:continue
        if mode=='raw' and c in blocked['raw']:continue
        if c not in latest or r['end']>=latest[c]['end']:latest[c]=r
    out=[]
    for c,r in sorted(latest.items()):
        t=r['ticker']
        if 6000<=r['sic']<7000 or (date.fromisoformat(cutoff)-date.fromisoformat(r['end'])).days>450:continue
        a=r['now']
        shares=a['shares'] or a['weighted']
        # Two extreme B/P ratios traced to shares reported in thousands.
        if r['id'] in units and mode!='asFiled':
            u=units[r['id']]
            assert not a['shares'] and u['period']==r['end']
            shares*=u['scale']
            assert abs(a['ni']/shares-u['eps'])<.005
            shares=u['commonShares']/1e6
        book=(a['equity'] or 0)-(a['pref'] or 0)
        if min(book,shares or 0,a['sales'] or 0,a['assets'] or 0)<=0:continue
        q=quotes['quotes'].get(t,{})
        if mark not in q or entry not in q:continue
        link=quotes['links'].get(t) if cutoff>=quotes['cutoff'] else None
        if mode=='splitAudit' and not link:link=quotes['links'].get(t)
        if mode=='anchored' and not link:continue
        cap=shares*q[mark][0]*(link['scale'] if link else 1)
        core,extra,rel=changes(r)
        out.append(dict(cik=c,ticker=t,id=r['id'],filed=r['filed'],industry=r['industry'],
                        bp=book/cap,anchor=bool(link),managerCount=votes[link['cusip']] if link else None,
                        core=core,extra=extra,relative=rel))
    for k in ('profitability','relativeMargin'):
        peers=defaultdict(list)
        for r in out:
            v=r['relative'][k]
            if v is not None:peers[r['industry']].append(v)
        all_values=sum(peers.values(),[])
        for r in out:
            p=peers[r['industry']]
            r['extra'][k]=above(r['relative'][k],median(p if len(p)>=3 else all_values)) if all_values else None
    return sorted(out,key=lambda r:(-r['bp'],r['cik']))

def retain(r,omit=None):
    checks=r['core'] if omit=='coreOnly' else r['core']|r['extra']
    observed=[v for k,v in checks.items() if k!=omit and v is not None]
    return len(observed)>=cfg['minObserved'] and 2*sum(observed)>=len(observed)
