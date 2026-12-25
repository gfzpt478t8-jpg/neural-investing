"""Recompute operating deterioration rankings on archived, date-bounded records."""
from source import P,read,save
from datetime import date
from collections import defaultdict,Counter
from statistics import median,pstdev
from scipy.stats import rankdata
import json,math
def pick(d,*tags):
    return next((d[t] for t in tags if t in d),None)
def leverage(d):
    cash=pick(d,'CashCashEquivalentsAndShortTermInvestments')
    if cash==None:
        cash=d.get('CashAndCashEquivalentsAtCarryingValue')
        if cash!=None:cash+=pick(d,'ShortTermInvestments','MarketableSecuritiesCurrent') or 0
    due=pick(d,'LongTermDebtAndCapitalLeaseObligationsCurrent','LongTermDebtCurrent')
    short=pick(d,'ShortTermBorrowings','ShortTermDebtCurrent','CommercialPaper')
    cur=pick(d,'DebtCurrent')
    total=pick(d,'LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities','LongTermDebt')
    noncur=pick(d,'LongTermDebtAndCapitalLeaseObligationsNoncurrent','LongTermDebtAndCapitalLeaseObligations','LongTermDebtNoncurrent')
    if total!=None:debt=total+(short or 0)
    elif noncur!=None or cur!=None or due!=None or short!=None:
        debt=(noncur or 0)+(cur if cur!=None else (short or 0)+(due or 0))
    else:debt=None
    return (cash-debt)/d['Assets'] if debt!=None and cash!=None and d.get('Assets',0)>0 else None
def ratios(x,d):
    assert math.isclose(x['m']*x['s'],d['OperatingIncomeLoss'],abs_tol=1e-5)
    cfo=pick(d,'NetCashProvidedByUsedInOperatingActivities','NetCashProvidedByUsedInOperatingActivitiesContinuingOperations')
    capex=pick(d,'PaymentsToAcquirePropertyPlantAndEquipment','PaymentsForAdditionsToPropertyPlantAndEquipment','PaymentsToAcquireProductiveAssets')
    a=d.get('Assets',0)
    return dict(roa=d['OperatingIncomeLoss']/a if a>0 else None,fcf=(cfo-abs(capex))/a if a>0 and cfo!=None and capex!=None else None,ld=leverage(d))
def build():
    origins=read('origins');hist=read('history');samples=read('source')
    facts={k:v for q in samples.values() for k,v in q['rows'].items()}
    assert len(samples)==39 and set(facts)=={x['id']for x in hist}
    by=defaultdict(list);index={}
    for x in hist:
        by[x['cik']].append(x);index[x['id']]=x
        x.update(ratios(x,facts[x['id']]))
    rows=[]
    for inp in origins:
        r={k:v for k,v in inp.items() if k not in ('M','known','outcome')}
        x=index[r['id']]
        assert x['filed']<=str(r['y'])+'-09-30'
        annual=[x]
        for gap in (365,730):
            pairs=[]
            for a in by[x['cik']]:
                t=(date.fromisoformat(x['end'])-date.fromisoformat(a['end'])).days
                if abs(t-gap)<=45 and a['filed']<=x['filed']:pairs.append((abs(t-gap),a['id']))
            if not pairs:break
            annual.append(index[min(pairs)[1]])
        def avg(k):
            a=[v[k]for v in annual if v[k]!=None]
            return median(a)if len(a)>=2 else None
        r.update(history=[a['id']for a in annual],roa=avg('roa'),fcf=avg('fcf'),stable=-pstdev(v['m']for v in annual)if len(annual)>=2 else None,
                 ld=x['ld'],current=x['roa'])
        rows.append(r)
    return rows,origins
metrics=['roa','fcf','stable','ld','current']
def rank(rows,name,complete=True):
    cell=defaultdict(list)
    for r in rows:
        if complete and any(r[k]==None for k in metrics):continue
        cell[(r['y'],r['industry'])].append(r)
    for v in cell.values():
        n=len(v)//3
        if n<2:continue
        rank={}
        for k in metrics:
            x=[a for a in v if a[k]!=None]
            rank[k]={a['id']:float((i-.5)/len(x)) for a,i in zip(x,rankdata([r[k]for r in x]))}
        for a in v:
            q={k:rank[k].get(a['id'],.5) for k in metrics}
            q['quality']=(q['roa']+q['fcf']+q['stable'])/3
            a[name]=q
        for k in ('quality','ld','current'):
            ls=sorted(v,key=lambda a:(-a[name][k],int(a['cik'])))
            for i,r in enumerate(ls):
                r[name][k+'Tier']='high'if i<n else 'low' if i>=len(v)-n else 'mid'
def stats(v):
    count=len(v);known=[x for x in v if x['M']!=None];loss=sum(x['target']for x in known)
    return dict(n=count,matched=len(known),events=loss,rate=loss/len(known)if known else None,
                lower=loss/count if count else None,upper=(loss+count-len(known))/count if count else None)
def result(rows,method):
    v=[x for x in rows if method in x]
    q=dict(total=stats(v),issuers=len(set(x['cik']for x in v)),cells=len({(x['industry'],x['y'])for x in v}))
    for k in ('quality','ld','current'):
        for t in ['high','low']:
            q[k+'_'+t]=stats([x for x in v if x[method][k+'Tier']==t])
    a,b=q['quality_high'],q['ld_high']
    assert a['n']==b['n']
    a_only=[x for x in v if x[method]['qualityTier']=='high' and x[method]['ldTier']!='high']
    b_only=[x for x in v if x[method]['qualityTier']!='high' and x[method]['ldTier']=='high']
    assert len(a_only)==len(b_only)
    known_diff=b['events']-a['events']
    q.update(delta=b['rate']-a['rate'],overlap=a['n']-len(a_only),
             deltaLower=(known_diff-sum(x['M']==None for x in a_only))/a['n'],
             deltaUpper=(known_diff+sum(x['M']==None for x in b_only))/a['n'])
    return q
def run():
    rows,origins=build();assert len(rows)==len(origins)==9809
    rank(rows,'primary');rank(rows,'neutral',False)
    for r,x in zip(rows,origins):
        assert r['id']==x['id'] and (not x['known'] or x['known']<=str(r['y']+3)+'-09-30')
        r.update(M=x['M'],outcome=x['outcome'],known=x['known'],target=None if x['M']==None else x['M']-x['m']<=-.03)
    out=dict(all=stats(rows),coverage={k:sum(r[k]!=None for r in rows)for k in metrics},
             complete=sum(all(r[k]!=None for k in metrics) for r in rows))
    for k in ('primary','neutral'):
        q=result(rows,k)
        q['years']={y:result([r for r in rows if r['y']==y],k)for y in range(2018,2024)}
        q['wins']=sum(v['delta']>0 for v in q['years'].values())
        q['passed']=q['delta']>=.02 and q['wins']>=4 and q['deltaLower']>0
        out[k]=q
        print(k,{z:v for z,v in q.items()if z!='years'})
    print(out['coverage'],out['complete'],out['all'])
    save('ranked',rows)
    (P/'results.json').write_text(json.dumps(out,allow_nan=False,indent=1))
if __name__=='__main__':run()
