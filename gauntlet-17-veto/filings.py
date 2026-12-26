"""python gauntlet-17-veto/filings.py cache17 stock.zip history/company_
SEC FSDS 2014Q1 through 2018Q1, Q1 only, symbols_valid_meta.csv and SEC company_tickers snapshot.
Ticker matching on later survivors is retrospective. Monetary and share fields in millions.
"""
import re,gzip,sys,os,csv,subprocess,io,zipfile,json
from collections import defaultdict
from datetime import date
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parent
cache=Path(sys.argv[1])
def norm(name):
    name=name.upper().replace('&',' AND ')
    name=re.sub(r'\b(CLASS [AB]|COMMON STOCK|COMMON SHARES|ORDINARY SHARES|SHARES OF COMMON STOCK)\b.*','',name)
    name=re.sub(r'/[A-Z]{2}/?$','',name.strip())
    name=re.sub(r'\b(THE|INCORPORATED|INC|COMPANY|CO|CORP|CORPORATION|LTD|LIMITED|PLC|LP|LLC)\b',' ',name)
    return re.sub('[^A-Z0-9]','',name)
with zipfile.ZipFile(sys.argv[2]) as z,z.open('symbols_valid_meta.csv') as f:
    meta={r['Symbol']:r['Security Name'] for r in csv.DictReader(io.TextIOWrapper(f,encoding='latin1'))
          if r['Symbol'].isalpha() and len(r['Symbol'])<=5 and r['ETF']=='N' and r['Test Issue']=='N'
          and not re.search('WARRANT|PREFERRED|DEPOSITARY|NOTES DUE|RIGHTS|UNITS',r['Security Name'].upper())}
byname=defaultdict(set)
for t,name in meta.items():
    byname[norm(name)].add(t)
current={r['ticker']:str(r['cik_str']) for r in json.loads(Path(sys.argv[3]).read_text()).values()
         if r['ticker'] in meta and norm(r['title'])==norm(meta[r['ticker']])}
ids={r['ticker']:str(r['cik_str']) for r in json.loads(Path(sys.argv[3]).read_text()).values()}
aliases=defaultdict(set)
for t,c in current.items():
    if len(norm(meta[t]))>=4:aliases[c].add(t)

def match(r):
    c=r['cik']
    name=norm(r['name'])
    choices=byname.get(name,set()) if len(name)>=4 else set()
    if len(choices)==1:
        t=next(iter(choices))
        if ids.get(t,c)==c and (not aliases[c] or t in aliases[c]):return t,'exact'
        return None
    if not choices and len(aliases[c])==1:return next(iter(aliases[c])),'sec'
    return None

stocks=dict(assets='Assets',currentAssets='AssetsCurrent',currentLiabilities='LiabilitiesCurrent',
    liabilities='Liabilities',equity='StockholdersEquity StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest',
    cash='CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsAndShortTermInvestments',
    currentDebt='DebtCurrent',due='LongTermDebtAndCapitalLeaseObligationsCurrent LongTermDebtCurrent',
    short='ShortTermBorrowings ShortTermDebtCurrent CommercialPaper',
    longDebt='LongTermDebtAndCapitalLeaseObligationsNoncurrent LongTermDebtNoncurrent',
    incl='LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities LongTermDebt',
    debt='DebtAndCapitalLeaseObligations DebtLongtermAndShorttermCombinedAmount',
    shares='CommonStockSharesOutstanding',dei='EntityCommonStockSharesOutstanding',pref='PreferredStockValue')
flows=dict(sales='Revenues SalesRevenueNet RevenueFromContractWithCustomerExcludingAssessedTax',
    ebit='OperatingIncomeLoss',ni='NetIncomeLoss ProfitLoss',
    cfo='NetCashProvidedByUsedInOperatingActivities NetCashProvidedByUsedInOperatingActivitiesContinuingOperations',
    capex='PaymentsToAcquirePropertyPlantAndEquipment PaymentsForAdditionsToPropertyPlantAndEquipment PaymentsToAcquireProductiveAssets',
    gross='GrossProfit',cost='CostOfRevenue CostOfGoodsAndServicesSold CostOfGoodsSold',
    weighted='WeightedAverageNumberOfSharesOutstandingBasic WeightedAverageNumberOfShareOutstandingBasicAndDiluted',
    buybacks='PaymentsForRepurchaseOfCommonStock',issuance='ProceedsFromIssuanceOfCommonStock',
    interest='InterestExpense InterestExpenseNonOperating')
tags={t:(b'0' if k in stocks else b'4',b'shares' if k in ('shares','weighted','dei') else b'USD')
      for k,v in (stocks|flows).items() for t in v.split()}

def extract(f):
    v={k:next((f[t] for t in names.split() if t in f),None) for k,names in (stocks|flows).items()}
    for k in ('shares','weighted','dei','cash','debt','capex','short','longDebt','due','incl','currentDebt'):
        if v[k] is not None and v[k]<0:v[k]=None
    if len({f[t] for t in flows['sales'].split() if t in f})>1:v['sales']=None
    if v['gross'] is None and None not in (v['sales'],v['cost']):v['gross']=v['sales']-v['cost']
    if v['currentDebt'] is None and (v['due'] is not None or v['short'] is not None):
        v['currentDebt']=(v['due'] or 0)+(v['short'] or 0)
    if v['debt'] is None:
        if v['incl'] is not None:v['debt']=v['incl']+(v['short'] or 0)
        elif v['longDebt'] is not None:v['debt']=v['longDebt']+(v['currentDebt'] or 0)
    if not v['shares'] and f.get('SharesOutstanding',0)>0:
        v['shares']=f['SharesOutstanding']
    # Flag weighted share units only when reported basic EPS supports an exact scale.
    eps=f.get('EarningsPerShareBasic',f.get('EarningsPerShareBasicAndDiluted'))
    if eps and abs(eps)>=.05 and v['ni'] and v['weighted']:
        implied=v['ni']/v['weighted']
        for scale in (.000001,.001,1000,1000000):
            if abs(implied/scale-eps)<=max(.0051,abs(eps)*.02):
                v['weightedScale']=scale
                v['weighted']*=scale
                break
    if v['shares'] and v['weighted'] and not .01<=v['shares']/v['weighted']<=100:
        v['shareConflict']=True
        v['shares']=v['weighted']=None
    return {k:x for k,x in v.items() if k not in ('incl','short','cost','dei')}

def parse(path):
    rows={}
    with zipfile.ZipFile(path) as z,z.open('sub.txt') as f:
        for r in csv.DictReader(io.TextIOWrapper(f,encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE):
            if r['form']!='10-K' or r['fp']!='FY' or int(r['sic'] or 0)<=0:continue
            if 6000<=int(r['sic'])<7000 or not r['period'] or r['period']>r['filed']:continue
            if r['filed'][:4]!=path.name[:4] or r['filed'][4:6]>'03':continue
            pair=match(r)
            rows[r['adsh']]=(r,pair or (None,None))
    facts=defaultdict(lambda:defaultdict(lambda:defaultdict(set)))
    selected=set(tags)|{'SharesOutstanding','EarningsPerShareBasic','EarningsPerShareBasicAndDiluted'}
    args=['grep','-aF']+sum((['-e','\t'+a+'\t'] for a in sorted(selected)),[])
    with subprocess.Popen(['unzip','-p',str(path),'num.txt'],stdout=subprocess.PIPE) as unzip:
        with subprocess.Popen(args,stdin=unzip.stdout,stdout=subprocess.PIPE,env=os.environ|{'LC_ALL':'C'}) as proc:
            for line in proc.stdout:
                a=line.split(b'\t')
                if a[7] or not a[8].strip():continue
                k,t=a[0].decode(),a[1].decode()
                if k not in rows:continue
                scale=1e6
                if t=='SharesOutstanding':
                    if a[6]!=b'EquityComponents=CommonStock;' or a[4:6]!=[b'0',b'shares']:continue
                elif a[6]:continue
                elif t in ('EarningsPerShareBasic','EarningsPerShareBasicAndDiluted'):
                    if a[4]!=b'4' or a[5] not in (b'USD',b'USD/shares'):continue
                    scale=1
                elif tags.get(t)!=(a[4],a[5]):continue
                if not a[2].startswith(b'dei/' if t=='EntityCommonStockSharesOutstanding' else b'us-gaap/'):continue
                facts[k][a[3].decode()][t].add(float(a[8])/scale)
        assert proc.returncode==0
    assert unzip.returncode==0
    out=[]
    for k,(r,(t,method)) in rows.items():
        days={d:{key:next(iter(v)) for key,v in m.items() if len(v)==1} for d,m in facts[k].items()}
        end=r['period']
        days.setdefault(end,{})
        iso=lambda s:date.fromisoformat(s).isoformat()
        prev=[d for d in days if 330<=(date.fromisoformat(end)-date.fromisoformat(d)).days<=400]
        last=max(prev,key=lambda d:(len(days[d]),d),default=None)
        a,b=extract(days[end]),extract(days.get(last,{}))
        sd=end if a['shares'] else None
        if not sd:
            sd=max((d for d in days if end<=d<=r['filed'] and days[d].get('EntityCommonStockSharesOutstanding',0)>0),default=None)
            if sd:a['shares']=days[sd]['EntityCommonStockSharesOutstanding']
        sic=int(r['sic'])
        out.append(dict(cik=r['cik'],ticker=t,name=r['name'],id=k,filed=iso(r['filed']),end=iso(end),
            priorEnd=iso(last) if last else None,sic=sic,industry=sic//100,country=r['countryinc'],match=method,
            security=meta.get(t),now=a,prior=b,shareDay=iso(sd) if sd else None))
    print(path,len(out),flush=True)
    return out

if __name__=='__main__':
    files=[cache/f'{y}q1.zip' for y in range(2014,2019)]
    with ThreadPoolExecutor(4) as pool:out=[r for g in pool.map(parse,files) for r in g]
    symbols,companies=defaultdict(set),defaultdict(set)
    for r in out:
        if r['ticker']:
            symbols[r['cik']].add(r['ticker'])
            companies[r['ticker']].add(r['cik'])
    for r in out:
        if len(symbols[r['cik']])!=1 or len(companies[r['ticker']])!=1:
            r['ticker']=r['security']=r['match']=None
    out.sort(key=lambda r:(r['filed'],r['id']))
    assert len({r['id'] for r in out})==len(out)
    print(len(out),len({r['cik'] for r in out}))
    for y in range(2014,2019):
        records=[r for r in out if r['filed'].startswith(str(y))]
        payload=json.dumps(records,separators=(',',':'),allow_nan=False).encode()
        (P/f'facts{y}.json.gz').write_bytes(gzip.compress(payload,mtime=0))
