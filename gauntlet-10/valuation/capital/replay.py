"""Recompute annual book capital and archive checks from original SEC facts."""
from fetch import load,save,P,tmp,group,selection
from collections import Counter
import sys
def derive(f):
    def tag(*candidates):return next(([k]for k in candidates if k in f),[])
    def amount(tags):return sum(f[t]for t in tags)if tags else None
    tags=dict(equity=tag('StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest','StockholdersEquity'),
              cash=tag('CashCashEquivalentsAndShortTermInvestments'))
    if not tags['cash']:
        if cash:=tag('CashAndCashEquivalentsAtCarryingValue'):
            tags['cash']=cash+tag('ShortTermInvestments','MarketableSecuritiesCurrent')
    short=tag('ShortTermBorrowings','ShortTermDebtCurrent','CommercialPaper')
    due=tag('LongTermDebtAndCapitalLeaseObligationsCurrent','LongTermDebtCurrent')
    current=tag('DebtCurrent') or due+short
    long=tag('LongTermDebtAndCapitalLeaseObligationsNoncurrent','LongTermDebtNoncurrent','LongTermDebtAndCapitalLeaseObligations')
    all_long=tag('LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities','LongTermDebt')
    all_debt=tag('DebtAndCapitalLeaseObligations','DebtLongtermAndShorttermCombinedAmount')
    if all_debt: debt,scope=all_debt,'total'
    elif long and (due or 'DebtCurrent' in current):debt,scope=long+current,'both'
    elif all_long: debt,scope=all_long+short,'longInclCurrent'
    elif long: debt,scope=long+current,'maturitiesUnclear'
    else:debt,scope=[],('currentOnly' if current else 'absent')
    tags['debt']=debt
    data={k:amount(t)for k,t in tags.items()}
    for k in ('cash','debt'):
        if data[k] is not None and data[k]<0:data[k]=None
    equity,cash,debt=(data[k]for k in ('equity','cash','debt'))
    ic=equity+debt-cash if None not in [equity,cash,debt]else None
    return data|dict(ic=ic),scope

def run(partial=False):
    selected,coverage=selection()
    output={};manifest={};scopes=Counter()
    for q in sorted(set(group(r)for r in selected.values())):
        path=tmp/(q+'.json.gz')
        if not path.exists() and partial:continue
        z=load(path)
        assert z['sha256']==coverage[q]['sha256'] and z['url']==coverage[q]['source']
        ids={a for a,r in selected.items()if group(r)==q}
        assert set(z['facts'])==ids,(q,ids-set(z['facts']))
        for a,f in z['facts'].items():
            r=selected[a]
            assert abs(f['OperatingIncomeLoss']-r['s']*r['m'])<1e-5,(a,r,f)
            output[a],scope=derive(f)
            scopes[scope]+=1
        manifest[q]=dict(url=z['url'],sha256=z['sha256'],n=len(ids),available=sum(output[a]['ic']is not None for a in ids))
    ok=sum(r['ic']is not None for r in output.values())
    print(len(manifest),'quarters',len(output),'filings',ok,'capital records',scopes,flush=True)
    save(P/'data.json.gz',output)
    save(P/'sources.json',dict(quarters=manifest,filings=len(output),observed=ok,scope=scopes))
def verify():
    selected,coverage=selection()
    source=load(P/'sources.json')
    data=load(P/'data.json.gz')
    assert set(data)==set(selected)
    assert len(data)==source['filings']==sum(source['scope'].values())
    quarters=source['quarters']
    for q,r in quarters.items():
        assert r['sha256']==coverage[q]['sha256'] and r['url']==coverage[q]['source']
    total=Counter()
    observed=Counter()
    for a,r in data.items():
        q=group(selected[a])
        total[q]+=1
        e,d,c=r['equity'],r['debt'],r['cash']
        if None in [e,d,c]:
            assert r['ic']is None
        else:
            assert d>=0 and c>=0 and abs(e+d-c-r['ic'])<1e-8
            observed[q]+=1
    assert set(total)==set(quarters)
    assert sum(observed.values())==source['observed']
    assert all(quarters[q]['n']==t and quarters[q]['available']==observed[q]for q,t in total.items())
    print('Verified',len(quarters),'archive hashes',len(data),'eligible filings',source['observed'],'invested capital values')

if __name__=='__main__':
    if '--check'in sys.argv:verify()
    else:run('--partial' in sys.argv)
