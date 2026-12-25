"""Form a December 20 snapshot from each year's SEC Q3 and Q4 submissions."""
from collections import Counter,defaultdict
import gzip,json
from pull import P,Q,T,flows

def derive(r,y):
    idx=defaultdict(set)
    for tag,end,q,v in r['facts']:
        idx[tag,end==r['end'] or tag.startswith('Entity'),q].add(v)
    def val(t,q=0,current=True):
        values=idx.get((t,current,q),())
        return next(iter(values)) if len(values)==1 else None
    def select(*tags):
        return next(([t]for t in tags if val(t)!=None),[])
    def amount(basis):
        return round(sum(val(t) for t in basis),8) if basis else None
    cash=select('CashCashEquivalentsAndShortTermInvestments')
    if not cash:
        cash=select('CashAndCashEquivalentsAtCarryingValue','Cash')
        if cash:cash+=select('ShortTermInvestments','MarketableSecuritiesCurrent','AvailableForSaleSecuritiesDebtSecuritiesCurrent','AvailableForSaleSecuritiesCurrent','DebtSecuritiesCurrent')
    short=select('ShortTermBorrowings','ShortTermDebtCurrent','CommercialPaper','LinesOfCreditCurrent')
    due=select('LongTermDebtAndCapitalLeaseObligationsCurrent','LongTermDebtCurrent')
    current=select('DebtCurrent') or due+short
    long=select('LongTermDebtAndCapitalLeaseObligationsNoncurrent','LongTermDebtAndCapitalLeaseObligations','LongTermDebtNoncurrent','NotesPayableNoncurrent','ConvertibleDebtNoncurrent')
    all_long=select('LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities','LongTermDebt')
    all_debt=select('DebtAndCapitalLeaseObligations','DebtLongtermAndShorttermCombinedAmount')
    if all_debt: debt,scope=all_debt,'total'
    elif long and (due or 'DebtCurrent' in current):debt,scope=long+current,'both'
    elif all_long: debt,scope=all_long+short,'longInclCurrent'
    elif long: debt,scope=long+current,'maturitiesUnclear'
    elif current: debt,scope=current,'currentOnly'
    else:debt,scope=[],'absent'
    if debt and not any('Lease' in t for t in debt):debt+=select('FinanceLeaseLiability','CapitalLeaseObligations')
    durations=[4] if r['form']=='10-K' else [1,3,2]
    choices=[(q,t)for q in durations for t in flows[:4]if val(t,q)!=None]
    q,t=next(((q,t)for q,t in choices if val('OperatingIncomeLoss',q)!=None),choices[0]if choices else (next((q for q in durations if val('OperatingIncomeLoss',q)!=None),durations[0]),None))
    shares=select('CommonStockSharesOutstanding','EntityCommonStockSharesOutstanding')
    count,source=amount(shares),''.join(shares)
    if not count or count<=0:
        count=val('WeightedAverageNumberOfSharesOutstandingBasic',q)
        source='weightedBasic' if count else ''
    data={k:v for k,v in r.items()if k!='facts'}
    return data|dict(y=y,industry=str(r['sic']).zfill(4)[:2],assets=val('Assets'),liabilities=val('Liabilities'),equity=val('StockholdersEquity'),cash=amount(cash),cashBasis=cash,debt=amount(debt),debtBasis=debt,debtScope=scope,shares=count,sharesBasis=source,quarters=q,sales=val(t,q),salesBasis=t,prior_sales=val(t,q,False),ebit=val('OperatingIncomeLoss',q),gross=val('GrossProfit',q))

def run():
    manifest={}
    n=0
    with gzip.GzipFile(P/'panel.part','wb',compresslevel=3,mtime=0)as out:
        out.write(b'[')
        for year in range(2014,2025):
            best={}
            for quarter in (4,3):
                key=f'{year}q{quarter}'
                path=T/(key+'.gz')
                if not path.exists():continue
                z=json.load(gzip.open(path))
                rows=z.pop('rows')
                manifest[key]=z
                for r in rows:
                    c=r['cik']
                    if c not in best or r['end']>best[c]['end'] or (r['end']==best[c]['end'] and (r['filed'],r['id'])<(best[c]['filed'],best[c]['id'])):best[c]=r
            for cik in sorted(best):
                data=derive(best[cik],year)
                if n:out.write(b',')
                n+=1
                out.write(json.dumps(data,separators=(',',':'),allow_nan=False).encode())
            print(year,len(best),flush=True)
        out.write(b']')
    (P/'panel.part').replace(P/'panel.json.gz')
    (P/'sources.json').write_text(json.dumps(manifest,indent=2))
    print(len(manifest),'archives',n,'rows')
if __name__=='__main__':run()
