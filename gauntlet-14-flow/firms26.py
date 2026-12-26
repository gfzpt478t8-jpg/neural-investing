"""Run python gauntlet-14-flow/firms26.py CACHE with SEC FSDS YYYYqX.zip,
2025Q1 through 2026Q3, and SEC company_tickers.json snapshot named company_.
US 10-K, annual periods ending 2025-01-01 through 2026-09-30. Q4 filing feed
unavailable, so no October or November 2026 filings. USD millions and million shares.
"""
import sys,os,csv,subprocess,io,zipfile,json
from collections import defaultdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'gauntlet-09/invest'))
from fetch import stock,flows
from replay import derive
cache=Path(sys.argv[1])
revenue=['Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax']
tags=stock|flows|set(revenue)|{'CommonStockSharesOutstanding','EntityCommonStockSharesOutstanding'}
def harvest(q):
    f=cache/(q+'.zip')
    dest=cache/(q+'.rows')
    if dest.exists():return
    with dest.open('wb') as out,subprocess.Popen(['unzip','-p',str(f),'num.txt'],stdout=subprocess.PIPE) as unzip:
        subprocess.run(['grep','-aF']+sum((['-e','\t'+tag+'\t'] for tag in tags),[]),env=os.environ|{'LC_ALL':'C'},stdin=unzip.stdout,stdout=out,check=True)
    assert unzip.returncode==0
quarters='2026q3 2026q2 2026q1 2025q4 2025q3 2025q2 2025q1'.split()
with ThreadPoolExecutor(5) as pool:list(pool.map(harvest,quarters))
g12=P.parent/'gauntlet-12-industry'
exclude=json.loads((g12/'exclude.json').read_text())
blocked=set(exclude['market'])
prior=[r for k in ('old','new') for r in json.loads((g12/(k+'.json')).read_text())]
blocked.update(r['cik'] for r in prior)
symbols=set(exclude['ticker'])|{r['ticker'] for r in prior}
ticker={}
for company in json.loads((cache/'company_').read_text()).values():
    cik=str(company['cik_str'])
    t=company['ticker']
    if cik not in blocked and t not in symbols and t.isalpha() and len(t)<=5:
        ticker.setdefault(cik,t)
def iso(s):return s[:4]+'-'+s[4:6]+'-'+s[6:]
def read(q):
    with zipfile.ZipFile(cache/(q+'.zip')) as z,z.open('sub.txt') as f:
        rows={r['adsh']:r for r in csv.DictReader(io.TextIOWrapper(f,encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE)
             if r['form']=='10-K' and r['fp']=='FY' and r['countryinc']=='US' and r['cik'] in ticker and r['filed']<='20261130'
             and '20250101'<=r['period']<='20260930' and int(r['sic'] or 0)>0 and not 6000<=int(r['sic'])<7000}
    facts=defaultdict(lambda:defaultdict(lambda:defaultdict(set)))
    with (cache/(q+'.rows')).open('rb') as f:
        for line in f:
            a=line.split(b'\t')
            key=a[0].decode()
            if key not in rows or any(a[6:8]) or not a[8].strip():continue
            tag=a[1].decode()
            if tag not in tags or not a[2].startswith((b'us-gaap/',b'dei/')):continue
            if a[4]!=(b'4' if tag in flows or tag in revenue else b'0'):continue
            if a[5]!=(b'shares' if tag.endswith('SharesOutstanding') else b'USD'):continue
            facts[key][a[3].decode()][tag].add(float(a[8])/1e6)
    return [(r,facts[k])for k,r in rows.items()]
def row(r,facts):
    c=r['cik'];end=r['period']
    def clean(day):return {k:next(iter(v)) for k,v in facts[day].items() if len(v)==1}
    a=clean(end)
    sales={a[k] for k in revenue if k in a}
    if len(sales)!=1:return
    s=next(iter(sales))
    if s<10:return
    x=derive({},a)
    ebit=a.get('OperatingIncomeLoss')
    shares=a.get('CommonStockSharesOutstanding')
    day=end
    if not shares or shares<=0:
        for d in sorted(facts,reverse=True):
            if end<=d<=r['filed'] and clean(d).get('EntityCommonStockSharesOutstanding',0)>0:
                shares=clean(d)['EntityCommonStockSharesOutstanding'];day=d;break
    if not shares or shares<=0:return
    return dict(cik=c,ticker=ticker[c],name=r['name'],id=r['adsh'],filed=iso(r['filed']),end=iso(end),sic=int(r['sic']),industry=int(r['sic'])//100,
                s=s,ebit=ebit,m=ebit/s if ebit is not None else None,bv=a.get('StockholdersEquity',x['equity']),cfo=x['cfo'],capex=x['capex'],
                cash=x['cash'],debt=x['debt'],scope=x['debtScope'],shares=shares,shareDay=iso(day),forecast=c in exclude['forecast'])
with ThreadPoolExecutor(5) as pool:
    records=[v for part in pool.map(read,quarters) for v in part]
latest={}
for r,f in sorted(records,key=lambda v:(v[0]['period'],v[0]['filed'])):latest[r['cik']]=r,f
output=[z for r,f in latest.values() if (z:=row(r,f))]
output.sort(key=lambda r:r['ticker'])
assert len(output)==len({r['ticker'] for r in output})==len({r['cik'] for r in output})
assert all(r['ticker'] not in symbols and r['cik'] not in blocked and r['shareDay']<=r['filed']<='2026-11-30' for r in output)
print(len(output),sum(not x['forecast'] for x in output))
(P/'firms26.json').write_text(json.dumps(output,separators=(',',':'),allow_nan=False))
