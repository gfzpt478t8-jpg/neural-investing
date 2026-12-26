"""Rebuild from repository root with stock.zip, history/company_ and cache17/cache18 SEC archives."""
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gzip, json, os, runpy, subprocess, sys

P=Path(__file__).resolve().parent
G=P.parent/'gauntlet-17-veto'

def archive(year):
    return P.parent/('cache17' if year<2019 else 'cache18')/f'{year}q1.zip'

def save(path,data):
    path.write_bytes(gzip.compress(json.dumps(data,separators=(',',':'),allow_nan=False).encode(),mtime=0))

def build(year):
    # Reuse the same ticker matches, comparable dates and unit corrections as G17.
    argv=sys.argv
    try:
        sys.argv=['filings.py','cache18','stock.zip','history/company_']
        parse=runpy.run_path(str(G/'filings.py'))['parse']
    finally:
        sys.argv=argv
    rows=parse(archive(year))
    symbols,companies=defaultdict(set),defaultdict(set)
    for r in rows:
        if r['ticker']:
            symbols[r['cik']].add(r['ticker'])
            companies[r['ticker']].add(r['cik'])
    for r in rows:
        if len(symbols[r['cik']])!=1 or len(companies[r['ticker']])!=1:
            r['ticker']=r['security']=r['match']=None
    rows.sort(key=lambda r:(r['filed'],r['id']))
    assert len({r['id'] for r in rows})==len(rows)
    save(P/f'facts{year}.json.gz',rows)

# Reuse G17 sales/interest, keeping exactly the same fiscal endpoints.
TAGS={
    'InventoryNet':('inventory','0'),
    'CostOfRevenue':('cost','4'),
    'CostOfGoodsAndServicesSold':('cost','4'),
    'CostOfGoodsSold':('cost','4'),
    'SellingGeneralAndAdministrativeExpense':('sga','4'),
    'LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths':('due1','0'),
    'LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo':('due2','0'),
}

def extra(year):
    with gzip.open((G if year<2019 else P)/f'facts{year}.json.gz') as f:rows=json.load(f)
    endpoints={}
    out={}
    for r in rows:
        acc=r['id']
        out[acc]={}
        for slot,endpoint in [('now','end'),('prior','priorEnd')]:
            out[acc][slot]=dict(inventory=None,sales=r[slot]['sales'],cost=None,sga=None,
                                 interest=r[slot]['interest'],due1=None,due2=None)
            if r[endpoint]:endpoints[acc,r[endpoint].replace('-','')]=slot
    facts=defaultdict(set)
    args=['grep','-aF']+sum((['-e','\t'+a+'\t'] for a in TAGS),[])
    with subprocess.Popen(['unzip','-p',str(archive(year)),'num.txt'],stdout=subprocess.PIPE) as unzip:
        with subprocess.Popen(args,stdin=unzip.stdout,stdout=subprocess.PIPE,env=os.environ|{'LC_ALL':'C'}) as proc:
            for line in proc.stdout:
                a=line.split(b'\t')
                if a[5]!=b'USD' or a[6] or a[7] or not a[8].strip() or not a[2].startswith(b'us-gaap/'):continue
                acc,t,d=a[0].decode(),a[1].decode(),a[3].decode()
                if (acc,d) not in endpoints or t not in TAGS or a[4].decode()!=TAGS[t][1]:continue
                facts[acc,endpoints[acc,d],TAGS[t][0]].add(float(a[8])/1e6)
        assert proc.returncode==0
    assert unzip.returncode==0
    for (acc,slot,name),values in facts.items():
        if len(values)==1 and min(values)>=0:out[acc][slot][name]=next(iter(values))
    print(year,len(out),Counter(k for item in out.values() for k,v in item['now'].items() if v is not None),flush=True)
    return out

def all_extras():
    with ThreadPoolExecutor(4) as pool:
        out={a:r for g in pool.map(extra,range(2014,2020)) for a,r in g.items()}
    save(P/'extras.json.gz',out)

if __name__=='__main__':
    for y in (2019,2020):build(y)
    all_extras()
