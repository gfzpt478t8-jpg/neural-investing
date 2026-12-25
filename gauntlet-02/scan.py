from fetch import *
import re
def tags(s):
 x=json.load(open(cache/s))
 for ns in ('us-gaap','dei','ifrs-full'):
    for tag,a in x['facts'].get(ns,{}).items():
        for unit in ('USD','shares'):
            for r in a['units'].get(unit,[]):
                if r['form'] in ('10-K','10-Q','20-F') and '2021-08-01'<=r['filed']<='2021-12-30' and r['end']>='2021-09-01':
                    yield tag,r
if __name__=='__main__':
 for s in names:
    if not (cache/s).exists():print(s,'MISSING');continue
    print(s,' '.join(f"{t}={r['val']/1e6:g}" for t,r in tags(s) if (t in ('Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet','OperatingIncomeLoss','CashAndCashEquivalentsAtCarryingValue','ShortTermInvestments','CommonStockSharesOutstanding','EntityCommonStockSharesOutstanding','MarketableSecuritiesCurrent','DebtCurrent','ConvertibleNotesPayable','NotesPayableCurrent','ShortTermBorrowings','RevenueFromContractWithCustomerIncludingAssessedTax') or re.search('^(LongTermDebt|ConvertibleDebt)',t)) and (not r.get('start') or r['start']>='2021-07-01')))
