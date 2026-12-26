from math import ceil
from collections import Counter
from localdata import cfg,read,save
from veto import accounts
from providers import compare

def build():
    prices=read('prices.json.gz')
    anchors=read('anchors.json.gz')
    counts,skip=compare(read('providers.json.gz'))
    prior=set(read('prior.json.gz'))
    events=read('events.json')
    supplement=read('priceSupplement.json.gz')
    gaps={(y,t) for t,y,_ in prices['checks']['above2pp']}
    history=[]
    extra=[]
    audit=[]
    coverage={}
    for y in cfg['formation']:
        k=str(y)
        universe=accounts(y)
        mark,entry=prices['calendar'][k]
        exit=prices['calendar'][str(y+1)][1]
        rows=[]
        for c,r in universe.items():
            a=r['now']
            t=r['ticker']
            f=anchors[k]['links'].get(t)
            q=prices['quotes'].get(t,{})
            shares=a['shares'] or a['weighted']
            book=(a['equity'] or 0)-(a['pref'] or 0)
            if not f or min(a['sales'] or 0,a['assets'] or 0,book,shares or 0)<=0:continue
            if not all(d in q for d in (mark,entry)):continue
            cap=q[mark][0]*f['scale']*shares
            rows.append(dict(y=y,cik=c,ticker=t,id=r['id'],filed=r['filed'],flags=r['flags'],
                  bp=book/cap,cusip=f['cusip'],owners=counts[y][f['cusip']],prior=c in prior,
                  gap=(y,t) in gaps,factor=q[exit][1]/q[entry][1] if exit in q else None))
        rows.sort(key=lambda r:(-r['bp'],r['cik']))
        assert len(rows)==len({r['ticker'] for r in rows})
        n=ceil(len(rows)/3)
        for i,r in enumerate(rows):
            r.update(cheap=i<n,band=i*5//n)
        coverage[y]=dict(eligible=len(rows),cheap=n,incomplete=sum(r['factor'] is None for r in rows[:n]),
                         ownerMatches=sum(r['owners']>0 for r in rows))
        history.extend(rows)
        used={r['cik'] for r in rows}
        for s in supplement:
            c=s['cik']
            if s['y']==y and c in universe and c not in used:
                extra.append(dict(s,flags=universe[c]['flags'],id=universe[c]['id']))
        for e in events:
            if entry<e['date']<=exit:
                r=universe.get(e['cik'])
                audit.append(dict(ticker=e['ticker'],kind=e['kind'],y=y,date=e['date'],
                    id=r['id'] if r else None,flags=r['flags'] if r else None,primaryUniverse=e['cik'] in used))
    save('audit.json.gz',history)
    save('supplement.json.gz',extra)
    save('coverage.json',dict(years=coverage,omittedPairs=skip,positions=sum(v.total() for v in counts.values()),
         events=audit,uncoveredEvents=sorted({e['ticker'] for e in events}-{e['ticker'] for e in audit})))
    print(coverage)
if __name__=='__main__':build()
