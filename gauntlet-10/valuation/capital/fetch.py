from pathlib import Path
import gzip,json,hashlib,zipfile,subprocess,time,os
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
P=Path(__file__).resolve().parent
tmp=Path('/tmp/capital10')
def load(p):
    with (gzip.open(p) if str(p).endswith('.gz') else open(p))as f:return json.load(f)
def save(p,v):
    out=p.with_suffix(p.suffix+'.tmp')
    b=json.dumps(v,allow_nan=False,separators=(",",":"),sort_keys=True).encode()
    out.write_bytes(gzip.compress(b,mtime=0) if p.suffix==".gz" else b)
    out.replace(p)
def baseline():
    return next(d for d in (P.parent,P.parents[1]/'g09',P.parents[1]/'gauntlet-09') if (d/'sec/panel.json.gz').exists()and(d/'identity/blocked.json').exists())
def selection():
    root=baseline()
    block=set(load(root/'identity/blocked.json')['all'])
    rows=load(root/'sec/panel.json.gz')
    selected={r['id']:r for r in rows if r['cik']not in block and '2010-01-01'<=r['filed']<='2024-09-30'}
    return selected,load(root/'sec/coverage.json')['quarters']
flows={'OperatingIncomeLoss'}
stock=set('StockholdersEquity StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest CashAndCashEquivalentsAtCarryingValue CashCashEquivalentsAndShortTermInvestments ShortTermInvestments MarketableSecuritiesCurrent DebtCurrent LongTermDebtAndCapitalLeaseObligationsCurrent LongTermDebtCurrent ShortTermBorrowings ShortTermDebtCurrent CommercialPaper LongTermDebtNoncurrent LongTermDebtAndCapitalLeaseObligationsNoncurrent LongTermDebt LongTermDebtAndCapitalLeaseObligations LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities DebtAndCapitalLeaseObligations DebtLongtermAndShorttermCombinedAmount'.split())
def group(r):return r['filed'][:4]+'q'+str((int(r['filed'][5:7])-1)//3+1)
def pull(q):
    dst=tmp/(q+'.json.gz')
    if dst.exists()and load(dst)['sha256']==coverage[q]['sha256']:return
    ids={a:r['end'].replace('-','')for a,r in selected.items() if group(r)==q}
    z=tmp/(q+'.zip')
    url='https://www.sec.gov/files/dera/data/financial-statement-data-sets/'+q+'.zip'
    if not z.exists() or not zipfile.is_zipfile(z):
        time.sleep(.5)
        subprocess.run(['curl','-fsSL','--max-time','90','--retry','2',url,'-o',str(z)],check=True)
    with z.open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
    assert h==coverage[q]['sha256'] and url==coverage[q]['source'],(q,h)
    with zipfile.ZipFile(z)as zipf,zipf.open('num.txt')as f:k=f.readline().split().index(b'value')
    rows=defaultdict(lambda:defaultdict(set))
    # Pre-filter numeric rows to the relevant US-GAAP tags.
    args=['grep','-aF']+sum((['-e','\t'+t+'\tus-gaap/']for t in stock|flows),[])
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
    selected,coverage=selection()
    qs=sorted(set(map(group,selected.values())),key=lambda q:(q[-1]!='1',q))
    print(len(selected),len(qs),flush=True)
    with ThreadPoolExecutor(4)as e:list(e.map(pull,qs))
