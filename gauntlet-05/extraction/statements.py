"""Annual and matching comparative year-to-date observations, SEC dates inclusive."""
from datetime import date,timedelta
from collections import defaultdict

def days(start,end):return (date.fromisoformat(end)-date.fromisoformat(start)).days
def shift(d,n):return str(date.fromisoformat(d)+timedelta(days=n))
SALES=('Revenues','RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet',
       'RevenueFromContractWithCustomerIncludingAssessedTax','RevenuesNetOfInterestExpense')
EBIT=('OperatingIncomeLoss',)
PARTIAL=('SalesRevenueGoodsNet','SalesRevenueServicesNet')
WEIGHTED='WeightedAverageNumberOfSharesOutstandingBasic'
COVER='EntityCommonStockSharesOutstanding'
BALANCE='CommonStockSharesOutstanding'
CASH=('CashAndCashEquivalentsAtCarryingValue','Cash')
INV=('ShortTermInvestments','MarketableSecuritiesCurrent','AvailableForSaleSecuritiesDebtSecuritiesCurrent','AvailableForSaleSecuritiesCurrent')
FIN=('FinanceLeaseLiability','CapitalLeaseObligations')
TAGS=set(SALES+EBIT+CASH+INV+FIN)|set('''
CashCashEquivalentsAndShortTermInvestments
DebtCurrent ShortTermBorrowings NotesPayableCurrent CommercialPaper
ShortTermBankLoansAndNotesPayable ShortTermDebtCurrent LongTermNotesAndLoans
LongTermDebtAndCapitalLeaseObligations LongTermDebtAndCapitalLeaseObligationsCurrent
LongTermDebtAndCapitalLeaseObligationsNoncurrent
LongTermDebt LongTermDebtNoncurrent LongTermDebtCurrent ConvertibleDebtNoncurrent
ConvertibleDebtCurrent ConvertibleLongTermNotesPayable ConvertibleNotesPayableCurrent NotesPayableNoncurrent SecuredDebtCurrent
FinanceLeaseLiabilityCurrent FinanceLeaseLiabilityNoncurrent
CapitalLeaseObligationsCurrent CapitalLeaseObligationsNoncurrent
MinorityInterest NonredeemableNoncontrollingInterest RedeemableNoncontrollingInterestEquityCarryingAmount
'''.split())|{WEIGHTED,COVER,BALANCE}
def extract(raw):
    # Goods or services are the primary sales line in these issuers' pre-ASC 606 filings.
    alts={29534:'SalesRevenueGoodsNet',860730:'SalesRevenueServicesNet',16918:'SalesRevenueGoodsNet',
          935703:'SalesRevenueGoodsNet',1637459:'SalesRevenueGoodsNet'}
    alts.update({c:'SalesRevenueGoodsNet' for c in (21344,200406,310158)})
    alt=alts.get(int(raw['cik']))
    obs=[]
    # Early filings present gross receipts as sales and subtract excise tax separately.
    # STZ amounts transcribed from the cited consolidated statements of income.
    stz_tax={'2014-08-31':327.0,'2015-02-28':644.1,'2015-08-31':346.2,'2016-02-29':675.4,
             '2016-08-31':382.8,'2017-02-28':730.1,'2017-08-31':392.5,'2018-02-28':741.8}
    pm_tax={(r.get('start'),r['end'],r['accn']):r['val']/1e6 for r in raw['facts'].get('us-gaap',{}).get('ExciseAndSalesTaxes',{}).get('units',{}).get('USD',[])}
    for ns in ('us-gaap','dei'):
        for t,d in raw['facts'].get(ns,{}).items():
            if t not in TAGS and t!=alt:continue
            # MA's contracts tag is gross of customer rebates. Revenues is net.
            if int(raw['cik'])==1141391 and t=='RevenueFromContractWithCustomerExcludingAssessedTax':continue
            if int(raw['cik'])==80424 and t=='Revenues' and any(r.get('end','')<'2016-01-01' for r in d['units'].get('USD',[])):
                d={'units':{'USD':[r for r in d['units'].get('USD',[]) if r.get('end','')>='2016-01-01']}}
            if int(raw['cik'])==29915 and t=='Revenues':continue
            u='shares' if t in (WEIGHTED,COVER,BALANCE) else 'USD'
            for r in d['units'].get(u,[]):
                if r['form'] not in ('10-K','10-Q','10-K/A','10-Q/A'):continue
                if r['filed']>='2026-12-21' or r['filed']<r['end'] or r['end']<'2011-01-01':continue
                o=dict(tag=t,filed=r['filed'],end=r['end'],accn=r['accn'],form=r['form'],value=r['val']/1e6)
                if 'start' in r:
                    o.update(start=r['start'],n=days(r['start'],r['end'])+1)
                    if o['n']<70 or o['n']>380:continue
                if (int(raw['cik']),t) in ((1413329,'SalesRevenueNet'),(16918,'SalesRevenueGoodsNet')):
                    tax=(stz_tax.get(r['end']) if int(raw['cik'])==16918 and o.get('n',0)>150 else
                         pm_tax.get((r.get('start'),r['end'],r['accn'])))
                    if tax is None:continue
                    o.update(gross=o['value'],excise=tax,value=o['value']-tax)
                obs.append(o)
    return obs
def flow(rows,tags,end):
    """Use annual directly, otherwise annual + YTD - prior YTD with exact fiscal boundaries."""
    if tags==SALES:tags=SALES+PARTIAL
    a=[v for v in rows if v['tag'] in tags and v.get('start') and v['end']<=end]
    def order(v):return (v['filed'], -tags.index(v['tag']))
    direct=[v for v in a if v['end']==end]
    if not direct:return []
    direct.sort(key=lambda r:(r['n'],*order(r)),reverse=True)
    for curr in direct:
        if curr['n']>=350:return [curr]
        if curr['n']>290:continue
        years=[v for v in a if 350<=v['n']<=380 and days(v['end'],curr['start'])==1]
        if not years:continue
        fy=max(years,key=order)
        prev=[v for v in a if v['start']==fy['start'] and abs(v['n']-curr['n'])<=10 and abs(days(v['end'],end)-365)<=14]
        if not prev:continue
        prior=max(prev,key=lambda r:(r['accn']==curr['accn'],*order(r)))
        return [fy,curr,prior]
    return []
def number(parts):
    if not parts:return None
    if len(parts)==1:return parts[0]['value']
    return parts[0]['value']+parts[1]['value']-parts[2]['value']
def balance(rows,end,notes):
    b=defaultdict(list)
    for r in rows:
        if (r['end']==end and ('start' not in r or r['tag']==WEIGHTED)) or (r['tag']==COVER and 0<=days(end,r['end'])<=90):
            b[r['tag']].append(r)
    def pick(*keys):
        for k in keys:
            if b[k]:
                v=max(b[k],key=lambda r:(r['end'],r['filed'],-r.get('n',0)))
                return [v]
        return []
    def amt(group):return sum(r['value'] for r in group) if group else None
    cash=pick('CashCashEquivalentsAndShortTermInvestments')
    if not cash:
        cash=pick(*CASH)
        if cash:cash+=pick(*INV)
    fin=pick(*FIN) or (pick('FinanceLeaseLiabilityCurrent','CapitalLeaseObligationsCurrent')+pick('FinanceLeaseLiabilityNoncurrent','CapitalLeaseObligationsNoncurrent'))
    short=pick('ShortTermBorrowings','CommercialPaper','ShortTermBankLoansAndNotesPayable','ShortTermDebtCurrent')
    current=pick('DebtCurrent')
    combined=pick('LongTermDebtAndCapitalLeaseObligations')
    bundled=pick('LongTermDebtAndCapitalLeaseObligationsNoncurrent')
    if combined:
        debt=combined+short
    elif bundled:
        debt=bundled+(current or (pick('LongTermDebtAndCapitalLeaseObligationsCurrent','LongTermDebtCurrent')+short))
    else:
        noncurrent=pick('LongTermDebtNoncurrent','LongTermNotesAndLoans','NotesPayableNoncurrent','ConvertibleDebtNoncurrent','ConvertibleLongTermNotesPayable')
        cur=pick('LongTermDebtCurrent','NotesPayableCurrent','ConvertibleDebtCurrent','SecuredDebtCurrent','ConvertibleNotesPayableCurrent')
        if noncurrent:
            debt=noncurrent+(current or (cur+short))+fin
        elif pick('LongTermDebt'):
            debt=pick('LongTermDebt')+short+fin
        else:debt=(current or cur+short)+fin
    minority=pick('MinorityInterest','NonredeemableNoncontrollingInterest')+pick('RedeemableNoncontrollingInterestEquityCarryingAmount')
    cover=pick(COVER);basis=pick(BALANCE);weighted=pick(WEIGHTED)
    for items in (cover,basis):
        if not items:continue
        v=items[0]
        if v['value']<=0 or len({o['value'] for o in b[v['tag']] if o['accn']==v['accn'] and o['end']==v['end']})>1:
            notes.append('Ambiguous class count');items.clear()
    sh=cover or basis or weighted
    if sh and weighted and abs(amt(sh)/max(amt(weighted),.000001)-1)>.15:
        notes.append('Large difference from weighted basic count, check splits and share classes')
    if not cover and not basis and weighted:notes.append('Weighted basic share proxy, verify share classes')
    if not debt:notes.append('No mapped debt figure')
    if not cash:notes.append('No mapped cash figure')
    if not sh:notes.append('No mapped share count')
    result={'cash':cash,'debt':debt,'minority':minority,'shares':sh}
    return ({k:amt(v) for k,v in result.items()},dict(result,weighted=weighted))
