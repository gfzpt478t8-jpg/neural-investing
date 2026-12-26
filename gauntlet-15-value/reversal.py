"""60-month prior return through November, 17 months after December entry."""
from collections import defaultdict
from pathlib import Path
from math import isclose, prod
import sys,json,gzip
from market import ROOT,inputs

def build(db,rows):
    iv=defaultdict(list)
    for symbol,start,end in db.execute('select * from membership_intervals').fetchall():
        iv[symbol].append((str(start.date()),str(end.date()) if end else '9999'))
    db.execute('create temp table symbols (ticker varchar)')
    db.executemany('insert into symbols values (?)',[(t,) for t in {r['label'] for r in rows}|{'SPY'}])
    book=defaultdict(dict)
    calendar={}
    q=db.execute("""select ticker,cast(date as date),close,adj_close,stock_splits,source
                    from prices join symbols using(ticker)
                    where date between '2009-11-01' and '2025-12-31' and adj_close>0""")
    while batch:=q.fetchmany(25000):
        for symbol,d,c,a,s,src in batch:
            day=str(d)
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
        row={k:r[k] for k in ('y','cik','ticker','label')}
        start,finish=calendar[y-5,11],calendar[y,11]
        row['prior60']=b[finish]/b[start]-1 if start in b and finish in b else None
        row.update(stop17=None,exit17=None,f17=None)
        if y+2<=2025:
            last=calendar[y+2,5]
            mark=last if last<end and last in b else max(d for d in b if d<=last and d<end)
            if t=='NBL' and mark=='2020-10-02':
                mark='2020-09-30'
            assert mark==last or end<=last,(t,y,mark,end)
            row.update(f17=b[mark]/b[entry],stop17=mark,exit17=mark<last)
            if r['exit']:
                assert mark==r['stop'] and isclose(row['f17'],r['factor'])
        out.append(row)
    return out

if __name__=='__main__':
    cache=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'cache13'
    database, rows=inputs(cache)
    output=build(database,rows)
    print('coverage',len(output),'prior60',sum(r['prior60'] is not None for r in output),'f17',sum(r['f17'] is not None for r in output))
    (ROOT/'reversal.json.gz').write_bytes(gzip.compress(json.dumps(output,separators=(',',':'),allow_nan=False).encode(),mtime=0))
