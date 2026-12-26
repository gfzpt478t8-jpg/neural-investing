"""Rebuild stock.zip marks, check ratios against independent series and retain separate exit marks."""
import csv,gzip,hashlib,io,json,math,sys
from collections import defaultdict,Counter
from statistics import median
from pathlib import Path
from zipfile import ZipFile
import duckdb

P=Path(__file__).resolve().parent
stock=P.parent/'stock.zip'
cache=P.parent/'cache13'
years=range(2014,2019)

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def save(name,x):
    data=json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
    (P/name).write_bytes(gzip.compress(data,mtime=0))

def extract():
    with ZipFile(stock) as z:
        with z.open('symbols_valid_meta.csv') as f:
            names={r['Symbol'] for r in csv.DictReader(io.TextIOWrapper(f,encoding='latin1'))
                   if r['Test Issue']=='N' and r['ETF']=='N' and r['Symbol'].isalpha() and len(r['Symbol'])<=5}
        dates=[r[:10].decode() for r in z.read('etfs/SPY.csv').splitlines()[1:]]
        def last(y,m):return max(d for d in dates if d[:7]==f'{y}-{m:02}')
        calendar={y:[last(y,3),last(y,4)] for y in range(2014,2020)}
        december={y:last(y-1,12) for y in years}
        days={d.encode() for pair in calendar.values() for d in pair}|{d.encode() for d in december.values()}
        out={}
        for path in z.namelist():
            t=Path(path).stem
            if t not in names and t not in ('SPY','IWM'):continue
            q={}
            for line in z.read(path).splitlines():
                if line[:10] not in days or b'null' in line:continue
                a=line.split(b',')
                if not all(a[4:6]):continue
                vals=list(map(float,a[4:6]))
                if all(math.isfinite(x) and x>0 for x in vals):
                    q[a[0].decode()]=[float(format(x,'.9g')) for x in vals]
            if q:out[t]=q
    return calendar,december,out

def supplement(cal,quotes):
    with gzip.open(P.parent/'gauntlet-09/universe.json.gz') as f:sample=json.load(f)
    labels=defaultdict(set)
    ciks=defaultdict(set)
    links=defaultdict(list)
    for r in sample:
        c,t=r['cik'],r['label']
        labels[c].add(t)
        ciks[t].add(c)
        links[c].append((r['y'],r['ticker']))
    db=duckdb.connect(config={'threads':3})
    db.read_parquet(str(cache/'membership_intervals.pq')).create_view('membership')
    db.read_parquet(str(cache/'prices.pq')).create_view('prices')
    iv=defaultdict(list)
    for t,s,e in db.execute('select * from membership').fetchall():
        iv[t].append((str(s.date()),str(e.date()) if e else '9999'))
    book=defaultdict(dict)
    q=db.execute("""select ticker,cast(date as date),close,adj_close,source from prices
        where date between '2014-03-01' and '2019-04-30' and close>0 and adj_close>0
        and coalesce(volume,1)>0 and source not like 'carried%'""")
    while batch:=q.fetchmany(30000):
        for t,d,p,a,s in batch:
            if t in ciks:book[t][str(d)]=(p,a,s)
    gaps=[];other=[];outliers=[]
    for c,ts in sorted(labels.items()):
        if len(ts)!=1:continue
        t=next(iter(ts))
        if len(ciks[t])!=1:continue
        for y in years:
            mark,entry=cal[y]
            term=cal[y+1][1]
            periods=[end for start,end in iv[t] if start<=mark<entry<end]
            if len(periods)!=1:continue
            b=book[t]
            if mark not in b or entry not in b:continue
            stop=max(d for d in b if entry<=d<=term and d<periods[0])
            ticker=min(links[c],key=lambda x:(abs(x[0]-y),x))[1]
            f1=b[stop][1]/b[entry][1]
            q=quotes.get(ticker,{})
            if all(d in q for d in (mark,entry,term)) and '-' not in t:
                if stop==term:
                    delta=abs(q[term][1]/q[entry][1]-f1)
                    gaps.append(delta)
                    if delta>.02:outliers.append([ticker,y,round(delta,5)])
                continue
            other.append(dict(y=y,cik=c,ticker=ticker,label=t,mark=mark,entry=entry,stop=stop,
                price=b[mark][0],f1=f1,early=stop<term,source=b[mark][2],stopSource=b[stop][2]))
    checks=dict(overlap=len(gaps),medianAbsFactorGap=median(gaps),within1pp=sum(g<=.01 for g in gaps),
                above2pp=outliers,supplement=len(other),early=sum(r['early'] for r in other))
    return checks,other

if __name__=='__main__':
    cal,dec,quotes=extract()
    print(len(quotes),cal,dec,flush=True)
    checks,extra=supplement(cal,quotes)
    base='https://github.com/Johnbrick123/sp500-data/releases/download/data/'
    sources={base+k+'.parquet':sha(cache/(k+'.pq')) for k in ('prices','membership_intervals')}
    sources['https://www.kaggle.com/datasets/jacksoncrow/stock-market-dataset']=sha(stock)
    save('prices.json.gz',dict(calendar=cal,december=dec,quotes=quotes,sources=sources,checks=checks))
    save('priceSupplement.json.gz',extra)
    print(checks)
