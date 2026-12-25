"""Condense filed consolidated SEC Financial Statement Data Set facts."""
import csv,gzip,hashlib,io,json,os,subprocess,time,zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
P=Path(__file__).parent
T=P/'tmp';T.mkdir(exist_ok=True)
Q=[f'{y}q{q}' for q in (4,3)for y in (2024,2014,2023,2015,2022,2016,2021,2017,2020,2018,2019)]
flows='Revenues RevenueFromContractWithCustomerExcludingAssessedTax SalesRevenueNet RevenueFromContractWithCustomerIncludingAssessedTax OperatingIncomeLoss GrossProfit WeightedAverageNumberOfSharesOutstandingBasic'.split()
stock='Assets Liabilities StockholdersEquity CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsAndShortTermInvestments Cash ShortTermInvestments MarketableSecuritiesCurrent AvailableForSaleSecuritiesDebtSecuritiesCurrent AvailableForSaleSecuritiesCurrent DebtSecuritiesCurrent DebtCurrent DebtAndCapitalLeaseObligations DebtLongtermAndShorttermCombinedAmount LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities LongTermDebtAndCapitalLeaseObligationsCurrent LongTermDebtCurrent ShortTermBorrowings ShortTermDebtCurrent CommercialPaper LongTermDebtNoncurrent LongTermDebtAndCapitalLeaseObligationsNoncurrent LongTermDebtAndCapitalLeaseObligations LongTermDebt NotesPayableNoncurrent ConvertibleDebtNoncurrent FinanceLeaseLiability CapitalLeaseObligations LinesOfCreditCurrent CommonStockSharesOutstanding'.split()
def iso(s):return s[:4]+'-'+s[4:6]+'-'+s[6:]
def get(q):
    p=T/(q+'.zip');out=T/(q+'.gz')
    if out.exists():return
    url='https://www.sec.gov/files/dera/data/financial-statement-data-sets/'+q+'.zip'
    if not p.exists() or not zipfile.is_zipfile(p):
        time.sleep(.3)
        subprocess.run(['curl','-fsSL','--max-time','90','--retry','2',url,'-o',str(p)],check=True)
    with p.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    with zipfile.ZipFile(p)as z:
        with z.open('sub.txt')as f:
            sub={r['adsh']:dict(cik=str(int(r['cik'])),id=r['adsh'],name=r['name'],sic=int(r['sic']or 0),country=r['countryinc'],filed=iso(r['filed']),end=iso(r['period']),form=r['form'],fp=r['fp'])for r in csv.DictReader(io.TextIOWrapper(f,encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE)if r['form']in ('10-Q','10-K')and r['filed']<=q[:4]+'1220' and r['period']>=q[:4]+'0501' and r['period']<=r['filed']}
        with z.open('num.txt')as f:k=f.readline().split().index(b'value')
    tags=flows+stock+['EntityCommonStockSharesOutstanding']
    index={key.encode():r['end'].replace('-','').encode()for key,r in sub.items()}
    tags={t.encode():j for j,t in enumerate(tags)}
    raw=defaultdict(list)
    with subprocess.Popen(['unzip','-p',str(p),'num.txt'],stdout=subprocess.PIPE)as src:
        args=['grep','-aF']+sum((['-e','\t'+t.decode()+'\t']for t in tags),[])
        with subprocess.Popen(args,stdin=src.stdout,stdout=subprocess.PIPE,env={'LC_ALL':'C'})as proc:
            for line in proc.stdout:
                a=line.split(b'\t');key=a[0];tag=a[1]
                if key not in index or tag not in tags or any(a[6:k]) or not a[k].strip():continue
                if not a[2].startswith((b'us-gaap/',b'dei/')):continue
                if a[5]!=(b'shares'if b'Shares'in tag else b'USD'):continue
                end=index[key]
                if tag==b'EntityCommonStockSharesOutstanding':
                    if a[3]<end:continue
                elif a[3]!=end:
                    if tags[tag]>3 or not 9000<=int(end)-int(a[3])<=11000:continue
                raw[key.decode()].append([tag.decode(),iso(a[3].decode()),int(a[4]),float(a[k])/1e6])
        assert proc.returncode==0
    assert src.returncode==0
    size=p.stat().st_size;p.unlink()
    record=dict(url=url,sha256=h,count=len(sub),size=size,rows=[r|dict(facts=raw[key])for key,r in sub.items()])
    out.write_bytes(gzip.compress(json.dumps(record,separators=(',',':'),allow_nan=False).encode(),compresslevel=2,mtime=0))
    print(q,len(sub),size,flush=True)
if __name__=='__main__':
    with ThreadPoolExecutor(2)as e:list(e.map(get,Q))
