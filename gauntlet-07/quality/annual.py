"""Condense first-filed annual observations with SEC accession lineage. USD and shares in millions."""
from pathlib import Path
from datetime import date
from collections import defaultdict, Counter
import json, os

HERE=Path(__file__).resolve().parent
CACHE=Path(os.environ.get("SEC_FACTS_PATH","/tmp/gauntlet03-sec"))
def days(a,b):return (date.fromisoformat(b)-date.fromisoformat(a)).days
def read(p):return json.loads(Path(p).read_text())
SHARES=('WeightedAverageNumberOfDilutedSharesOutstanding','WeightedAverageNumberOfSharesOutstandingBasic')
REVENUE=('Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet','RevenueFromContractWithCustomerIncludingAssessedTax')
GOODS={91419,14693,56873,757011,2488,78003,29534,16918,935703,1637459,21344,200406,310158}
STZ={2015:644.1,2016:675.4,2017:730.1,2018:741.8}
FLOWS={
 'gross':('GrossProfit',),
 'ebit':('OperatingIncomeLoss',),
 'cfo':('NetCashProvidedByUsedInOperatingActivities','NetCashProvidedByUsedInOperatingActivitiesContinuingOperations'),
 'capex':('PaymentsToAcquirePropertyPlantAndEquipment','PaymentsForAdditionsToPropertyPlantAndEquipment','PaymentsToAcquireProductiveAssets'),
 'buybacks':('PaymentsForRepurchaseOfCommonStock','PaymentsForRepurchaseOfEquity'),
 'dividends':('PaymentsOfDividendsCommonStock','PaymentsOfDividends'),
 'sbc':('ShareBasedCompensation','AllocatedShareBasedCompensationExpense'),
 'acquisitions':('PaymentsToAcquireBusinessesNetOfCashAcquired','PaymentsToAcquireBusinessesGross'),
 'shares':SHARES,
}
def package(cik,ticker,report,raw):
    filed,accn,start,end=report
    tags={};flags=[]
    row=dict(cik=str(cik),ticker=ticker,start=start,end=end,filed=filed,accn=accn,
        url=f'https://www.sec.gov/Archives/edgar/data/{cik}/'+accn.replace('-','')+'/'+accn+'-index.htm',flags=flags,tags=tags)
    def pick(*names):
        return next(([k]for k in names if k in raw),[])
    def setfield(k,keys):
        tags[k]=keys
        row[k]=sum(raw[n]for n in keys) if keys else None
    for k,names in FLOWS.items():setfield(k,pick(*names))
    setfield('prior_shares',pick(*('prev_'+n for n in tags['shares'])))
    # Equity-unit errors in reported XBRL. Apply the same adjustment to the same-accession comparison.
    units={('MCD',2023):1e6,('MCD',2024):1e6,('MCD',2025):1e6,('SHW',2009):1e-3,
           ('MRK',2012):1e6,('NVDA',2010):1000,('NVDA',2011):1000,('CPAY',2011):1000,('CPAY',2012):1000}
    if (ticker,int(end[:4])) in units:
        row['share_multiplier']=units[ticker,int(end[:4])]
        for k in ('shares','prior_shares'):
            if row[k]:row[k]*=row['share_multiplier']
        flags.append('XBRL share scale adjustment')
    for k in ('capex','buybacks','dividends'):
        if (row[k] or 0)<0:
            row[k]=-row[k];flags.append('Normalized outflow sign '+k)
    if row['prior_shares'] and row['shares'] and not .5<row['shares']/row['prior_shares']<2:flags.append('Large share change')
    sales=list(REVENUE)
    if cik in GOODS:sales.append('SalesRevenueGoodsNet')
    if cik in [860730,1065088,1099590,1108524,1136893]:sales.append('SalesRevenueServicesNet')
    if cik==927066:sales+=['HealthCareOrganizationRevenue','HealthCareOrganizationPatientServiceRevenue']
    if cik==6201:sales.append('SalesRevenueServicesNet')
    if cik==1141391:sales=['Revenues','SalesRevenueNet']
    if cik in (80424,29915) and end<'2016':sales.remove('Revenues')
    setfield('sales',pick(*sales))
    if (cik==1413329 and tags['sales']==['SalesRevenueNet']) or (cik in (16918,14693) and tags['sales']==['SalesRevenueGoodsNet']):
        tax=raw.get('ExciseAndSalesTaxes') if cik in (1413329,14693) else STZ.get(int(end[:4]))
        if tax is not None:
            row['sales']-=tax
            row['excise']=tax
            tags['sales'].append('-ExciseAndSalesTaxes' if cik in (1413329,14693) else '-ExciseTaxIncomeStatement')
        else:
            flags.append('Excise adjustment unavailable')
            setfield('sales',[])
    setfield('da',pick('DepreciationDepletionAndAmortization','DepreciationAmortizationAndAccretionNet','DepreciationAndAmortization') or
        (pick('Depreciation','DepreciationAndDepletion')+pick('AmortizationOfIntangibleAssets') if pick('Depreciation','DepreciationAndDepletion') else []))
    if tags['da']==['Depreciation']:flags.append('Depreciation only')
    setfield('equity',pick('StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest','StockholdersEquity'))
    cash=pick('CashCashEquivalentsAndShortTermInvestments')
    if not cash:
        cash=pick('CashAndCashEquivalentsAtCarryingValue','Cash')
        if cash:cash+=pick('ShortTermInvestments','MarketableSecuritiesCurrent','AvailableForSaleSecuritiesDebtSecuritiesCurrent','AvailableForSaleSecuritiesCurrent')
    setfield('cash',cash)
    short=pick('ShortTermBorrowings','CommercialPaper','ShortTermDebtCurrent','ShortTermBankLoansAndNotesPayable')
    current=pick('DebtCurrent')
    due=pick('LongTermDebtCurrent','NotesPayableCurrent','ConvertibleDebtCurrent')
    lt=pick('LongTermDebtNoncurrent','NotesPayableNoncurrent','ConvertibleDebtNoncurrent','ConvertibleLongTermNotesPayable','LongTermNotesAndLoans','LongTermLoansPayable')
    fin=pick('FinanceLeaseLiability','CapitalLeaseObligations') or pick('FinanceLeaseLiabilityCurrent','CapitalLeaseObligationsCurrent')+pick('FinanceLeaseLiabilityNoncurrent','CapitalLeaseObligationsNoncurrent')
    bundle=pick('LongTermDebtAndCapitalLeaseObligationsNoncurrent','LongTermDebtAndCapitalLeaseObligations')
    allin=pick('LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities')
    if allin:debt=allin+short
    elif bundle:debt=bundle+(current or (pick('LongTermDebtAndCapitalLeaseObligationsCurrent','LongTermDebtCurrent')+short))
    elif lt and (due or current):debt=lt+(current or due+short)+fin
    elif 'LongTermDebt' in raw:debt=['LongTermDebt']+short+fin
    else:
        if lt and not due and not current:
            due=pick('LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths')
            flags.append('Debt maturity proxy' if due else 'Current maturities unmapped')
        debt=lt+(current or due+short)+fin
        if not lt and debt:flags.append('Long-term debt unmapped')
    if ticker=='VRSN' and int(end[:4])>=2013:
        senior=pick('SeniorNotes','SeniorLongTermNotes')
        debt=senior+pick('ConvertibleDebtCurrent') if senior else []
    if ticker=='VRSN' and int(end[:4]) in (2011,2012):
        debt=pick('ConvertibleDebtNoncurrent')+pick('LongTermDebt')
    if ticker=='DVA' and end=='2013-12-31':
        debt=pick('DebtInstrumentCarryingAmount')
        flags.append('Debt carrying value proxy')
    if ticker=='IDXX' and 'LinesOfCreditCurrent' in raw:debt+=['LinesOfCreditCurrent']
    if ticker=='GM':flags.append('Includes captive finance business')
    if ticker=='USG' and end=='2016-12-31':flags.append('Scope change after L&W divestiture')
    if ticker=='DVA' and end=='2017-12-31':flags.append('Scope change after discontinued operations')
    if row['capex']==None and ticker in ['VZ','WDAY'] and 'PaymentsToAcquireOtherProductiveAssets'in raw:
        setfield('capex',['PaymentsToAcquireOtherProductiveAssets'])
        flags.append('Capital spending includes other productive assets')
    if ticker=='ADP' and not row['capex']:
        setfield('capex',pick('PaymentsToAcquireOtherPropertyPlantAndEquipment'))
    if ticker in ('NVDA','WAT') and row['capex']==None:
        import re
        path=HERE/('nvda.json' if ticker=='NVDA' else 'waters.json')
        if path.exists() and accn in read(path):
            src=read(path)[accn]
            assert src['filed']==filed and accn.replace('-','') in src['url']
            value=int(re.search(r'\(\s*([0-9,]+)',src['line'])[1].replace(',',''))
            row['capex']=value/1000 if ticker=='WAT' or end<'2016' else value
            tags['capex']=['SECStatementCashFlow']
            row['capexSource']=src['url']
            flags.append('Capital spending includes intangibles or capitalized software')
    if ticker in ('ORCL','TMUS','DTV','AGN-old','RH','EBAY'):
        combined=pick('DebtAndCapitalLeaseObligations','DebtLongtermAndShorttermCombinedAmount')
        if combined:debt=combined
    if ticker=='BKNG' and not debt:
        debt=pick('ConvertibleDebt')
    if 'Long-term debt unmapped' in flags:
        if ticker in ('ORCL','TMUS','DTV','AGN-old','RH','EBAY') and combined or ticker in ('VRSN','DVA'):
            flags.remove('Long-term debt unmapped')
        else:debt=[]
    setfield('debt',debt)
    return row

def process(cik,ticker):
    data=read(CACHE/str(cik))
    assert int(data['cik'])==cik
    years=defaultdict(Counter)
    facts=defaultdict(lambda:defaultdict(set))
    previous=defaultdict(lambda:defaultdict(set))
    for k,datum in data['facts'].get('us-gaap',{}).items():
        for v in datum.get('units',{}).get('shares' if k in SHARES else 'USD',[]):
            if v.get('form')!='10-K' or v.get('fp')!='FY':continue
            end=v['end'];filed=v['filed'];start=v.get('start');accn=v['accn'];val=v['val']/1e6
            if end<'2008' or end>="2027" or filed>'2024-12-20':continue
            if start and not 350<=days(start,end)+1<=380:continue
            if k in SHARES and 350<=days(end,filed)<550:
                previous[(filed,accn)][(end,k)].add(val)
            if not (end>='2009' and 0<=days(end,filed)<=180):continue
            if start:years[(filed,accn,end)][start]+=1
            facts[(filed,accn,end)][(start,k)].add(val)
    seen=set()
    for (filed,accn,end),counts in sorted(years.items()):
        if end in seen or counts.most_common(1)[0][1]<5:continue
        start=counts.most_common(1)[0][0]
        seen.add(end)
        raw={k:next(iter(v))for (s,k),v in facts[(filed,accn,end)].items()if s in [start,None] and len(v)==1}
        for (prior,k),v in previous[(filed,accn)].items():
            if days(prior,start)==1 and len(v)==1:raw['prev_'+k]=next(iter(v))
        yield [cik,ticker,[filed,accn,start,end],raw]
def run():
    import gzip,sys
    p=HERE/'facts.json.gz';f=HERE/'issuers.json'
    if '--build' in sys.argv:
        universe=read(f)
        fs=[r for c,t in sorted(universe.items())if (CACHE/c).exists()for r in process(int(c),t)]
        p.write_bytes(gzip.compress(json.dumps(fs,allow_nan=False).encode(),mtime=0))
    rows=[package(*r)for r in json.loads(gzip.decompress(p.read_bytes()))]
    print(len(rows),len({r['cik']for r in rows}))
    print({k:sum(r[k] is not None for r in rows) for k in (*FLOWS,'sales','debt','da','cash','equity','prior_shares')})
    out=HERE/'annual.json';out.with_suffix('.tmp').write_text(json.dumps(rows,allow_nan=False,indent=1));out.with_suffix('.tmp').replace(out)
if __name__=='__main__':run()
