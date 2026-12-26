from sources import cache,P
import json,re,hashlib,gzip,subprocess,csv,io,zipfile
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor

def norm(s):
    junk=r'\b(INCORPORATED|INC|GROUP|GRP|HOLDINGS|HLDGS|CORPORATION|CORP|COM|COMMON|CO|COMPANY|THE|NEW|LTD|DE|DEL|LLC|PLC|CLASS|CL|STOCK)\b'
    return re.sub('[^A-Z0-9]','',re.sub(junk,'',s.upper().split('/')[0]))

def select(y,d):
    ix=defaultdict(set)
    for k,(names,a,b,shares) in d['securities'].items():
        if len(k)==9 and a and b and len(shares)>=5:
            for n in names:ix[norm(n)].add(k)
    group=[]
    for r in json.loads((P/f'firms{y%100}.json').read_text()):
        key=norm(r['name'])
        if len(key)<4 or len(ix[key])!=1:continue
        group.append(dict(r,cusip=next(iter(ix[key]))))
    counts=Counter(r['cusip'] for r in group)
    group=[r for r in group if counts[r['cusip']]==1]
    group.sort(key=lambda r:hashlib.sha256(r['cik'].encode()).hexdigest())
    return group[:350] if y==2026 else group

def quote(t):
    path=cache/(t+'.prices')
    if not path.exists():
        url=f'https://api.stockanalysis.com/api/symbol/s/{t}/history?range=5Y&period=Daily'
        res=subprocess.run(['curl','-fsSL','--retry','1','--max-time','20',url],capture_output=True)
        if res.returncode:return {}
        path.write_bytes(res.stdout)
    try:
        dates='2025-10-31 2026-06-30 2026-09-30 2026-10-30 2026-11-30 2026-12-01 2026-12-21 2026-12-24 2026-09-18 2026-09-21 2026-10-21 2026-10-20 2026-10-19 2026-12-18'.split()
        return {r['t']:[r['c'],r['a']] for r in json.loads(path.read_bytes())['data'] if r['t'] in dates}
    except (ValueError,TypeError,KeyError):return {}

def old(tickers):
    z=zipfile.ZipFile(P.parent/'stock.zip')
    dates=set('2012-10-31 2013-06-28 2013-09-30 2013-10-31 2013-11-29 2013-12-02 2013-12-31 2014-01-02 2014-03-03 2014-06-02 2014-12-02'.split())
    out={}
    for t in tickers:
        out[t]={}
        if 'stocks/'+t+'.csv' not in z.namelist():continue
        for line in z.read('stocks/'+t+'.csv').splitlines():
            if line[:10].decode() in dates and b'null' not in line:
                a=line.decode().split(',')
                out[t][a[0]]=[float(a[4]),float(a[5])]
    return out

if __name__=='__main__':
    import sys
    y=int(sys.argv[1])
    d=json.load(gzip.open(cache/f'{y}.json.gz'))
    tickers=[r['ticker'] for r in select(y,d)]
    print(y,len(tickers),flush=True)
    if y==2026:
        tickers=list(dict.fromkeys('NABL SHEN MATW VRRM FBRT NXRT AMSF CCOI IJR IWM SPY'.split()+tickers))
        with ThreadPoolExecutor(7) as pool:out=dict(zip(tickers,pool.map(quote,tickers)))
    else:out=old(tickers)
    (P/f'quotes{y}.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':')))
