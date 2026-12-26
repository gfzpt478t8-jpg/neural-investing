"""April re-formation of still-listed prior December members.
Cap scales prior statement shares by price movement only. No issuance or buyback updates.
Each fN is cumulative gross wealth through April N, with zero-interest cash from exit.
"""
from collections import Counter,defaultdict
from pathlib import Path
from math import prod,isclose
import sys,gzip,json
from market import ROOT,inputs

def build(db,rows):
    iv=defaultdict(list)
    for symbol,start,end in db.execute('select * from membership_intervals').fetchall():
        iv[symbol].append((str(start.date()),str(end.date()) if end else '9999'))
    db.execute('create temp table symbols (ticker varchar)')
    db.executemany('insert into symbols values (?)',[(t,) for t in {r['label'] for r in rows}|{'SPY'}])
    book=defaultdict(dict)
    splits=defaultdict(list)
    calendar={}
    close=defaultdict(dict)
    q=db.execute("""select ticker,cast(date as date),close,adj_close,stock_splits,source
                    from prices join symbols using(ticker)
                    where date between '2011-11-01' and '2026-04-30' and adj_close>0""")
    while batch:=q.fetchmany(25000):
        for symbol,d,c,a,s,src in batch:
            day=str(d)
            if s and s!=1:splits[symbol].append((day,s))
            if symbol=='SPY':
                calendar[d.year,d.month]=max(calendar.get((d.year,d.month),''),day)
            book[symbol][day]=a
            if d.month in (12,4):close[symbol][day]=(c,src)
    out=[]
    for r in rows:
        t,y,entry=r['label'],r['y'],r['entry']
        b=book[t]
        ends=[e for start,e in iv[t] if start<=entry<e]
        assert len(ends)==1,(t,y,ends)
        end=ends[0]
        entry=calendar[y+1,4]
        if end<=entry:continue
        assert entry in b,(t,y,entry,end)
        row={k:r[k] for k in ('y','cik','ticker','label')}
        row.update(entry=entry,date=entry)
        start,finish=calendar[y-2,3],calendar[y+1,3]
        row['prior36']=b[finish]/b[start]-1 if start in b and finish in b else None
        mom=calendar[y,4]
        row['mom']=b[finish]/b[mom]-1 if mom in b and finish in b else None
        old,oldsrc=close[t][r['date']]
        cur,src=close[t][entry]
        assert old>0 and cur>0 and (oldsrc=='yahoo')==(src=='yahoo'),(y,t,oldsrc,src)
        row['split']=prod(v for d,v in splits[t] if r['date']<d<=entry)
        row['cap']=r['cap']*cur/old*(1 if src=='yahoo' else row['split'])
        assert isclose(b[entry]/b[r['entry']],prod(r['monthly'][:4]),rel_tol=1e-10)
        for h in range(1,6):
            f,e,s=f'f{h}',f'exit{h}',f'stop{h}'
            row[f]=row[e]=row[s]=None
            if y+1+h>2026:continue
            last=calendar[y+1+h,4]
            mark=last if last<end and last in b else max(d for d in b if d<=last and d<end)
            if t=='NBL' and mark=='2020-10-02':
                mark='2020-09-30'
            assert mark==last or end<=last,(t,y,mark,end)
            row[f]=b[mark]/b[entry]
            row[e]=mark<last
            row[s]=mark
            if h>1 and row[f'exit{h-1}']:
                assert row[f]==row[f'f{h-1}']
        out.append(row)
    return out

if __name__=='__main__':
    cache=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'cache13'
    database, rows=inputs(cache)
    output=build(database,rows)
    for h in range(1,6):
        print(h,Counter(r[f'exit{h}'] for r in output))
    print('formation coverage',len(output),'excluded',len(rows)-len(output))
    (ROOT/'april.json.gz').write_bytes(gzip.compress(json.dumps(output,separators=(',',':'),allow_nan=False).encode(),mtime=0))
