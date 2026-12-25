from pathlib import Path
import gzip,json,hashlib,zipfile,subprocess,time,tempfile,os
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
P=Path(__file__).parent
tmp=Path('/tmp/invest09')
def load(p):return json.load(gzip.open(p) if str(p).endswith('.gz') else open(p))
def save(p,v):p.write_bytes(gzip.compress(json.dumps(v,allow_nan=False,separators=(',',':'),sort_keys=True).encode(),mtime=0))
def selection():
    root=P.parent.parent
    def where(n):
        return next(d for d in (root/f'g{n}',root/f'gauntlet-{n}') if d.exists())
    members={r['cik']for a in load(where('08')/'universe/members.json').values()for r in a}
    rows=load(where('07')/'sec/panel.json.gz')
    selected={r['id']:{k:r[k]for k in ('cik','filed','end')}for r in rows if r['cik']in members and r['filed']>='2013-10-01'}
    save(P/'selection.json.gz',selected)
    return selected
flows=set('DepreciationDepletionAndAmortization DepreciationAndAmortization DepreciationDepletionAndAmortizationPropertyPlantAndEquipment Depreciation IncreaseDecreaseInOperatingAssetsAndLiabilities IncreaseDecreaseInWorkingCapital NetCashProvidedByUsedInOperatingActivities NetCashProvidedByUsedInOperatingActivitiesContinuingOperations PaymentsToAcquirePropertyPlantAndEquipment PaymentsForAdditionsToPropertyPlantAndEquipment PaymentsToAcquireProductiveAssets OperatingIncomeLoss'.split())
stock=set('Assets Liabilities StockholdersEquity StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsAndShortTermInvestments ShortTermInvestments MarketableSecuritiesCurrent DebtCurrent LongTermDebtAndCapitalLeaseObligationsCurrent LongTermDebtCurrent ShortTermBorrowings ShortTermDebtCurrent CommercialPaper LongTermDebtNoncurrent LongTermDebtAndCapitalLeaseObligationsNoncurrent LongTermDebt LongTermDebtAndCapitalLeaseObligations LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities DebtAndCapitalLeaseObligations DebtLongtermAndShorttermCombinedAmount'.split())
def group(r):return r['filed'][:4]+'q'+str((int(r['filed'][5:7])-1)//3+1)
def pull(q):
    dst=tmp/(q+'.json.gz')
    if dst.exists():return
    ids={a:r['end'].replace('-','')for a,r in selected.items() if group(r)==q}
    z=tmp/(q+'.zip')
    url='https://www.sec.gov/files/dera/data/financial-statement-data-sets/'+q+'.zip'
    if not z.exists():
        time.sleep(.5)
        subprocess.run(['curl','-fsSL','--max-time','90','--retry','2',url,'-o',str(z)],check=True)
    with z.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    with zipfile.ZipFile(z)as zipf,zipf.open('num.txt')as f:k=f.readline().split().index(b'value')
    rows=defaultdict(lambda:defaultdict(set))
    # Limit processing to exact accession prefixes.
    args=['grep','-aF']+sum((['-e',a+'\t']for a in ids),[])
    with subprocess.Popen(['unzip','-p',str(z),'num.txt'],stdout=subprocess.PIPE)as src:
        with subprocess.Popen(args,stdin=src.stdout,stdout=subprocess.PIPE,env=os.environ|{'LC_ALL':'C'})as proc:
            for line in proc.stdout:
                v=line.split(b'\t');a=v[0].decode();t=v[1].decode()
                if a not in ids or t not in flows and t not in stock:continue
                if not v[2].startswith(b'us-gaap/')or v[3].decode()!=ids[a] or v[5]!=b'USD' or any(v[6:k]) or not v[k].strip():continue
                if v[4]!=(b'4' if t in flows else b'0'):continue
                rows[a][t].add(float(v[k])/1e6)
        assert proc.returncode==0
    assert src.returncode==0
    facts={a:{t:next(iter(v))for t,v in dd.items()if len(v)==1}for a,dd in rows.items()}
    save(dst,dict(url=url,sha256=h,facts=facts))
    z.unlink()
    print(q,len(facts),len(ids),flush=True)
if __name__=='__main__':
    tmp.mkdir(exist_ok=True)
    selected=load(P/'selection.json.gz') if (P/'selection.json.gz').exists()else selection()
    qs=sorted(set(map(group,selected.values())),key=lambda q:(q[-1]!='1',q<'2023',q))
    with ThreadPoolExecutor(4)as e:list(e.map(pull,qs))
    save(P/'source.json.gz',{q:load(tmp/(q+'.json.gz')) for q in qs})
