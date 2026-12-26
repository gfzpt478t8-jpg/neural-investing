"""Rebuild market.json with python3 market.py [cache]. Unit gross factors, not returns."""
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
    with gzip.open(ROOT.parent/'gauntlet-09/audit.json.gz') as src:
        rows=[r for r in json.load(src) if not r['virgin']]
    assert len(rows)==len({(r['y'],r['cik']) for r in rows})==1485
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
                    where date>='2014-06-01' and adj_close>0""")
    while batch:=q.fetchmany(25000):
        for symbol,d,c,a,s,src in batch:
            day=str(d)
            if s and s!=1:splits[symbol].append((day,s))
            if symbol=='SPY':
                calendar[d.year,d.month]=max(calendar.get((d.year,d.month),''),day)
            book[symbol][day]=(c,a,src)
    out=[]
    for r in rows:
        t,y,entry=r['label'],r['y'],r['entry']
        b=book[t]
        ends=[e for start,e in iv[t] if start<=entry<e]
        assert len(ends)==1,(t,y,ends)
        end=ends[0]
        d2,d3=calendar[y,6],calendar[y,9]
        def split(i,j):
            return prod(v for d,v in splits[t] if i<d<=j)
        def price(d):
            if d not in b or not b[d][0]:return None
            c,_,src=b[d]
            # Use close, excluding dividends. Undo Yahoo splits after Q3.
            return c*split(d3,'9999') if src=='yahoo' else c/split(d,d3)
        def stop(day):
            return day if day<end and day in b else max(d for d in b if d<=day and d<end)
        row={k:r[k] for k in ('y','cik','ticker','label','entry','stop','exit')}
        row.update(d2=d2,d3=d3,q2=price(d2),q3=price(d3),split=split(d2,d3))
        for m in (1,3,6,12):
            last=calendar[y+1,m]
            mark=stop(last)
            factor=b[mark][1]/b[entry][1]
            assert isclose(factor,prod(r['monthly'][:m]),rel_tol=1e-10),(t,y,m,mark,factor)
            row['f'+str(m)]=factor
        assert mark==r['stop'] and isclose(row['f12'],r['factor'],rel_tol=1e-10)
        row.update(f24=None,stop24=None,exit24=None)
        # Exclude incomplete cohorts including early exits, even when a mark exists.
        if y<=2023:
            last=calendar[y+2,12]
            mark=stop(last)
            assert mark==last or end<=last,(t,y,mark,end)
            row.update(f24=b[mark][1]/b[entry][1],stop24=mark,exit24=mark<last)
            if r['exit']:assert row['f24']==row['f12']
        out.append(row)
    return out

if __name__=='__main__':
    cache=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'cache13'
    output=build(*inputs(cache))
    print(len(output),'matched all horizons through 12 months')
    print(Counter((r['exit24'],r['split']!=1,bool(r['q2'] and r['q3'])) for r in output))
    (ROOT/'market.json').write_text(json.dumps(output,separators=(',',':'),allow_nan=False))
