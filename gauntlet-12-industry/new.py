"""From root run python gauntlet-12-industry/new.py CACHE. CACHE needs exclude.json, company_ from SEC company_tickers.json, and SEC FSDS YYYYqX.zip."""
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
quarters='2026q1 2025q4 2025q3 2025q2 2025q1'.split()
with ThreadPoolExecutor(5) as pool:list(pool.map(harvest,quarters))
exclude=json.loads((cache/'exclude.json').read_text())
blocked=set(exclude['forecast'])
symbols=set(exclude['ticker'])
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
             if r['form']=='10-K' and r['fp']=='FY' and r['countryinc']=='US' and r['cik'] in ticker and r['filed']<='20260325'
             and r['period']>='20250101' and int(r['sic'] or 0)>0 and not 6000<=int(r['sic'])<7000}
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
    c=r['cik'];end=r['period'];prior=str(int(end)-10000)
    def clean(day):return {k:next(iter(v)) for k,v in facts[day].items() if len(v)==1}
    def income(f):
        sales={f[k]for k in revenue if k in f}
        return next(iter(sales))if len(sales)==1 else None
    a,b=clean(end),clean(prior)
    s,p=income(a),income(b)
    op='OperatingIncomeLoss'
    if not s or s<50 or not p or p<=0 or op not in a or op not in b or abs(a[op]/s)>1:return
    x=derive({},a)
    shares=a.get('CommonStockSharesOutstanding')
    shareDay=end
    if not shares:
        for d in sorted(facts,reverse=True):
            if end<=d<=r['filed'] and clean(d).get('EntityCommonStockSharesOutstanding'):
                shares=clean(d)['EntityCommonStockSharesOutstanding'];shareDay=d;break
    return dict(cik=c,ticker=ticker[c],name=r['name'],id=r['adsh'],filed=iso(r['filed']),end=iso(end),sic=int(r['sic']),industry=int(r['sic'])//100,
                s=s,m=a[op]/s,priorS=p,priorM=b[op]/p,g=s/p-1,capex=x['capex'],priorCapex=derive({},b)['capex'],cash=x['cash'],debt=x['debt'],scope=x['debtScope'],
                shares=shares,shareDay=iso(shareDay)if shares else None,raw=c in set(exclude['raw']))
with ThreadPoolExecutor(5) as pool:
    records=[v for part in pool.map(read,quarters) for v in part]
latest={}
for r,f in sorted(records,key=lambda v:(v[0]['period'],v[0]['filed'])):latest[r['cik']]=r,f
output=[z for r,f in latest.values() if (z:=row(r,f))]
print(len(output),sum(x['debt']!=None and x['shares']!=None for x in output))
(P/'new.json').write_text(json.dumps(output,separators=(',',':'),allow_nan=False))
