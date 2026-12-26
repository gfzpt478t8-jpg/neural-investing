"""Run from repo root: python gauntlet-14-flow/firms13.py sec12 stock.zip history/company_
Requires 2013 SEC FSDS archives, Kaggle symbols_valid_meta.csv and SEC ticker snapshot.
US nonfinancial, reported by Nov 30 2013. USD and shares in millions.
Ticker matching is a retrospective survivor screen.
"""
import re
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
quarters='2013q1 2013q2 2013q3 2013q4'.split()
with ThreadPoolExecutor(5) as pool:list(pool.map(harvest,quarters))
g12=P.parent/'gauntlet-12-industry'
exclude=json.loads((g12/'exclude.json').read_text())
blocked=set(exclude['market'])
prior=[r for k in ('old','new') for r in json.loads((g12/(k+'.json')).read_text())]
blocked.update(r['cik'] for r in prior)
symbols=set(exclude['ticker'])|{r['ticker'] for r in prior}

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
current={r['ticker']:r for r in json.loads(Path(sys.argv[3]).read_text()).values()}
ticker={}
method={}
for t,name in meta.items():
    if t not in current or t in symbols:continue
    cik=str(current[t]['cik_str'])
    if cik in blocked:continue
    if norm(current[t]['title'])==norm(name) and len(norm(name))>=4:
        ticker.setdefault(cik,t)
        method[cik]='sec'
def link(r):
    c=r['cik']
    if c in blocked:return False
    key=norm(r['name'])
    if len(key)>=4 and len(byname[key])==1:
        symbol=next(iter(byname[key]))
        if symbol in symbols:return False
        if symbol in current and str(current[symbol]['cik_str'])!=c:return False
        if c in ticker and ticker[c]!=symbol:return False
        ticker[c]=symbol
        method[c]='exact'
    return c in ticker
def iso(s):return s[:4]+'-'+s[4:6]+'-'+s[6:]
def read(q):
    with zipfile.ZipFile(cache/(q+'.zip')) as z,z.open('sub.txt') as f:
        rows={r['adsh']:r for r in csv.DictReader(io.TextIOWrapper(f,encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE)
             if r['form']=='10-K' and r['fp']=='FY' and r['countryinc']=='US' and r['filed']<='20131130'
             and '20120701'<=r['period']<='20131130' and int(r['sic'] or 0)>0 and not 6000<=int(r['sic'])<7000 and link(r)}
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
                cash=x['cash'],debt=x['debt'],scope=x['debtScope'],shares=shares,shareDay=iso(day),forecast=c in exclude['forecast'],match=method[c],security=meta[ticker[c]])
records=[v for q in quarters for v in read(q)]
latest={}
for r,f in sorted(records,key=lambda v:(v[0]['period'],v[0]['filed'])):latest[r['cik']]=r,f
output=[z for r,f in latest.values() if (z:=row(r,f))]
output.sort(key=lambda r:r['ticker'])
assert len(output)==len({r['ticker'] for r in output})==len({r['cik'] for r in output})
assert all(r['ticker'] not in symbols and r['cik'] not in blocked and r['shareDay']<=r['filed']<='2013-11-30' for r in output)
print(len(output),sum(not x['forecast'] for x in output))
(P/'firms13.json').write_text(json.dumps(output,separators=(',',':'),allow_nan=False))
