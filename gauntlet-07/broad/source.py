"""Fetch SEC financial statement archives, retaining only contemporaneous issuer facts."""
from pathlib import Path
import gzip,json,tempfile,subprocess,io,zipfile,hashlib,time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).parent
TAGS=('Assets','NetCashProvidedByUsedInOperatingActivities','NetCashProvidedByUsedInOperatingActivitiesContinuingOperations','PaymentsToAcquirePropertyPlantAndEquipment','PaymentsForAdditionsToPropertyPlantAndEquipment','PaymentsToAcquireProductiveAssets','CashAndCashEquivalentsAtCarryingValue','CashCashEquivalentsAndShortTermInvestments','ShortTermInvestments','MarketableSecuritiesCurrent','DebtCurrent','LongTermDebtAndCapitalLeaseObligationsCurrent','LongTermDebtCurrent','ShortTermBorrowings','ShortTermDebtCurrent','CommercialPaper','LongTermDebtNoncurrent','LongTermDebtAndCapitalLeaseObligationsNoncurrent','LongTermDebt','LongTermDebtAndCapitalLeaseObligations','LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities','Liabilities','OperatingIncomeLoss')
def read(k):return json.loads(gzip.decompress((P/(k+'.json.gz')).read_bytes()))
def save(k,data):(P/(k+'.json.gz')).write_bytes(gzip.compress(json.dumps(data,separators=(',',':'),allow_nan=False).encode(),mtime=0))
def census():
    prev=P.parent.parent/'g06'
    records=json.loads(gzip.decompress((prev/'forecasts.json.gz').read_bytes()))
    origins=[{k:x[k]for k in ('id','cik','s','m','end','filed','y','industry','M','outcome','known')}for x in records]
    issuers={x['cik']for x in records}
    save('origins',origins)
    filings=json.loads(gzip.decompress((prev/'sec'/'panel.json.gz').read_bytes()))
    save('history',[{k:x[k]for k in ('id','cik','s','m','end','filed')}for x in filings if x['cik']in issuers and '2014'<=x['filed']<='2023-09-30'])
def quarter(q):
    if (CACHE/(q+'.out')).exists():return json.loads((CACHE/(q+'.out')).read_text())
    url=f'https://www.sec.gov/files/dera/data/financial-statement-data-sets/{q}.zip'
    path=CACHE/(q+'.zip')
    if not path.exists():
        time.sleep(0.65)
        subprocess.run(['curl','-fsSL','--max-time','90','--retry','2',url,'-o',str(path)],check=True)
    hh=hashlib.sha256(path.read_bytes()).hexdigest()
    with zipfile.ZipFile(path) as z:
        with z.open('num.txt') as f:k=f.readline().decode().strip().split('\t').index('value')
    data=defaultdict(lambda:defaultdict(set))
    with subprocess.Popen(['unzip','-p',str(path),'num.txt'],stdout=subprocess.PIPE)as src:
        args=['grep','-aF']+sum((['-e','\t'+t+'\tus-gaap/'] for t in TAGS),[])
        with subprocess.Popen(args,stdin=src.stdout,stdout=subprocess.PIPE,env={'LC_ALL':'C'})as proc:
            for line in proc.stdout:
                a=line.split(b'\t');key=a[0].decode()
                if key not in index or a[5]!=b'USD' or any(a[6:k]) or not a[k].strip():continue
                if a[3]!=index[key]:continue
                tag=a[1].decode()
                if a[4]!=(b'4'if tag.startswith(('NetCashProvided','Payments','OperatingIncome'))else b'0'):continue
                data[key][tag].add(float(a[k])/1e6)
        assert proc.returncode==0
    assert src.returncode==0
    result=dict(url=url,digest=hh,rows={k:{t:next(iter(s)) for t,s in d.items()if len(s)==1}for k,d in data.items()})
    print(q,len(data),flush=True)
    (CACHE/(q+'.out')).write_text(json.dumps(result));path.unlink()
    return result
if __name__=='__main__':
    CACHE=Path('/tmp/broad07raw');CACHE.mkdir(exist_ok=True)
    census()
    index={x['id']:x['end'].replace('-','').encode()for x in read('history')}
    qs=[f'{y}q{q}'for y in range(2023,2013,-1) for q in range(1,5)if y<2023 or q<4]
    with ThreadPoolExecutor(3) as ex: save('source',dict(zip(qs,ex.map(quarter,qs))))
