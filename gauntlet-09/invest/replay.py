"""Reproduce annual reinvestment inputs from SEC consolidated tags, USD millions."""
from fetch import load,save,P,tmp,group
from collections import Counter

def derive(r,f):
    def tag(*candidates):return next(([k]for k in candidates if k in f),[])
    def amount(tags):return sum(f[t]for t in tags)if tags else None
    tags=dict(capex=tag('PaymentsToAcquirePropertyPlantAndEquipment','PaymentsForAdditionsToPropertyPlantAndEquipment','PaymentsToAcquireProductiveAssets'),
              da=tag('DepreciationDepletionAndAmortization','DepreciationAndAmortization'),
              cfo=tag('NetCashProvidedByUsedInOperatingActivities','NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'),
              nwcChange=tag('IncreaseDecreaseInWorkingCapital','IncreaseDecreaseInOperatingAssetsAndLiabilities'),
              assets=tag('Assets'),equity=tag('StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest','StockholdersEquity'),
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
    for k in ('capex','da','cash','debt'):
        if data[k] is not None and data[k]<0:data[k]=None
    equity,cash,debt=(data[k]for k in ('equity','cash','debt'))
    ic=equity+debt-cash if None not in [equity,cash,debt]else None
    return r|data|dict(ic=ic,debtScope=scope,tags=tags)

def build(source,selected):
    result={a:derive(r,source[group(r)]['facts'][a])for a,r in selected.items() if group(r) in source and a in source[group(r)]['facts']}
    summary=Counter(k for r in result.values()for k,v in r.items()if v is not None)
    print(len(source),'quarters',len(result),'filings',dict(summary))
    save(P/'data.json.gz',result)
    return result
if __name__=='__main__':build(load(P/'source.json.gz'),load(P/'selection.json.gz'))
