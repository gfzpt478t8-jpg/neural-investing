"""Rebuild market.json.gz with python3 market.py [cache]. Horizon values are gross factors, prior36 is a simple return."""
from collections import defaultdict, Counter
from math import prod, isclose
from pathlib import Path
import gzip, hashlib, json, subprocess, sys
import duckdb

ROOT = Path(__file__).resolve().parent
BASE = 'https://github.com/Johnbrick123/sp500-data/releases/download/data/'
HASH = {'prices':'600dd2f649c1906c422ae1d5170abe123df2dff183e4112e6c6e5582bb38e164',
        'membership_intervals':'a68fc79922980db6545d2d23e2e2ad8ac90c0a03072efeeb3dcbe1f73349998b'}

def inputs(cache):
    cache.mkdir(exist_ok=True, parents=True)
    db=duckdb.connect(config={'threads':3,'memory_limit':'500MB'})
    for k,digest in HASH.items():
        f=cache/(k+'.pq')
        if not f.exists():
            subprocess.run(['curl','-fsSL','--retry','2',BASE+k+'.parquet','-o',str(f)],check=True)
        with f.open('rb') as src:
            assert hashlib.file_digest(src,'sha256').hexdigest()==digest
        db.read_parquet(str(f)).create_view(k)
    with gzip.open(ROOT.parent/'gauntlet-09/universe.json.gz') as src:
        rows=json.load(src)
    assert len(rows)==len({(r['y'],r['cik']) for r in rows})==3203
    return db,rows

def build(db,rows):
    iv=defaultdict(list)
    for symbol,start,end in db.execute('select * from membership_intervals').fetchall():
        iv[symbol].append((str(start.date()),str(end.date()) if end else '9999'))
    db.execute('create temp table symbols (ticker varchar)')
    db.executemany('insert into symbols values (?)',[(t,) for t in {r['label'] for r in rows}|{'SPY'}])
    book=defaultdict(dict)
    splits=defaultdict(list)
    calendar={}
    q=db.execute("""select ticker,cast(date as date),close,adj_close,stock_splits,source
                    from prices join symbols using(ticker)
                    where date between '2011-11-01' and '2025-12-31' and adj_close>0""")
    while batch:=q.fetchmany(25000):
        for symbol,d,c,a,s,src in batch:
            day=str(d)
            if s and s!=1:splits[symbol].append((day,s))
            if symbol=='SPY':
                calendar[d.year,d.month]=max(calendar.get((d.year,d.month),''),day)
            book[symbol][day]=a
    out=[]
    for r in rows:
        t,y,entry=r['label'],r['y'],r['entry']
        b=book[t]
        ends=[e for start,e in iv[t] if start<=entry<e]
        assert len(ends)==1,(t,y,ends)
        end=ends[0]
        row={k:r[k] for k in ('y','cik','ticker','label','entry')}
        start,finish=calendar[y-3,11],calendar[y,11]
        row['prior36']=b[finish]/b[start]-1 if start in b and finish in b else None
        row['split']=prod(v for d,v in splits[t] if calendar[y-1,12]<d<=r['date'])
        for h in (1,3,5):
            f,e,s=f'f{h}',f'exit{h}',f'stop{h}'
            row[f]=row[e]=row[s]=None
            if y+h>2025:continue
            last=calendar[y+h,12]
            mark=last if last<end and last in b else max(d for d in b if d<=last and d<end)
            # Preserve the frozen G09 removal mark on every horizon.
            # NBL has two later sessions outside G08's close extraction window.
            if t=='NBL' and mark=='2020-10-02':
                mark='2020-09-30'
            # BCR ceased trading before its index deletion, hold last mark.
            assert mark==last or end<=last or (t,mark)==('BCR-201712','2017-12-28')
            if h==1:
                assert mark==r['stop'] and (mark<last)==r['exit']
                assert isclose(b[mark]/b[entry],r['factor'],rel_tol=1e-10)
            elif row['exit1']:
                assert mark==row['stop1']
            row[f]=b[mark]/b[entry]
            row[e]=mark<last
            row[s]=mark
        out.append(row)
    return out

if __name__=='__main__':
    cache=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'cache13'
    database, rows=inputs(cache)
    output=build(database,rows)
    for h in (1,3,5):
        print(h,Counter(r[f'exit{h}'] for r in output))
    print('prior returns',sum(r['prior36'] is not None for r in output))
    (ROOT/'market.json.gz').write_bytes(gzip.compress(json.dumps(output,separators=(',',':'),allow_nan=False).encode(),mtime=0))
