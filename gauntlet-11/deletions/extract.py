"""Optional rebuild: python extract.py <raw-cache-directory>. Requires duckdb, numpy, scipy."""
import csv
import gzip
import hashlib
import json
import re
import sys
import urllib.request
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path

import duckdb
import numpy as np
from scipy.stats import rankdata

BASE = Path(__file__).resolve().parent
DATA = Path(sys.argv[1])
DATA.mkdir(parents=True, exist_ok=True)
URL = 'https://github.com/Johnbrick123/sp500-data/releases/download/data/'
sources = {name: URL + name for name in ('prices.parquet', 'membership_intervals.parquet')}
sources['changes'] = 'https://raw.githubusercontent.com/fja05680/sp500/master/inputs/sp500_changes.csv'
receipt = {}
for name, url in sources.items():
    path = DATA / name
    if not path.exists():
        urllib.request.urlretrieve(url, path)
    receipt[name] = dict(url=url, sha256=hashlib.sha256(path.read_bytes()).hexdigest())

db = duckdb.connect()
db.read_parquet(str(DATA / 'prices.parquet')).create_view('prices')
db.read_parquet(str(DATA / 'membership_intervals.parquet')).create_view('members')
members = [(t, str(s.date()), str(e.date()) if e else '9999') for t,s,e in
           db.execute('select ticker,start,"end" from members').fetchall()]
db.execute("""create temp view valid as select ticker, cast(date as date) as d, adj_close
           from prices where date between '2014-08-01' and '2026-04-15'
           and coalesce(volume,1)>0 and source not like 'carried%' and adj_close>0""")
dates = [str(x[0]) for x in db.execute("select d from valid where ticker='SPY' order by d").fetchall()]
index = {x:i for i,x in enumerate(dates)}
series = defaultdict(lambda: np.full(len(dates), np.nan))
cur = db.execute('select ticker,d,adj_close from valid')
while batch := cur.fetchmany(50000):
    for ticker,d,price in batch:
        if str(d) in index:
            series[ticker][index[str(d)]] = price

alias = {'CSC':'DXC','WYN':'WYND','ADS':'BFH','HFC':'DINO','GPS':'GAP'}
offsets = [-21,-1,0,1,21,22,63,64]

def build(r):
    date, symbol = r['date'], r['ticker']
    out = {k:r[k] for k in ('date','ticker','reason','source')}
    if r['reason'] not in ('market cap','bankruptcy'):
        return out
    i = bisect_left(dates, date) - 1
    entry = dates[i]
    key = alias.get(symbol, symbol)
    matches = [t for t,s,e in members if e==date and t.split('-')[0]==key]
    assert len(matches)==1, (date,key,matches)
    t = matches[0]
    available = sorted({x for x,s,e in members if s<=entry<e and (e!=date or x==t)})
    before = np.array([series[x][i-63:i+1] for x in available])
    eligible = np.isfinite(before).all(axis=1)
    pool = np.array(available)[eligible].tolist()
    controls = []
    if t in pool:
        p = before[eligible]
        metrics = np.array([p[:,-1]/p[:,-22],p[:,-1]/p[:,-2],np.std(p[:,1:]/p[:,:-1],axis=1)])
        ranks = rankdata(metrics,axis=1)/len(pool)
        dist = ((ranks-ranks[:,[pool.index(t)]])**2).sum(axis=0)
        controls = [pool[j] for j in np.argsort(dist,kind='stable') if pool[j]!=t][:5]
    def path(x):
        p = series[x][i+np.array(offsets)]
        base = next((v for v in p if np.isfinite(v)),1)
        return [round(float(v/base),9) if np.isfinite(v) else None for v in p]
    m = re.search(r'/announcements/(20\d{6})-',r['source'])
    out.update(label=t, entry=entry, pool=len(pool), controls=controls,
               dated_notice=bool(m and m[1]<entry.replace('-','')),
               sessions=[dates[i+o] for o in offsets],
               paths={x:path(x) for x in [t,'SPY',*controls]})
    return out

events = [build(r) for r in csv.DictReader((DATA/'changes').open())
          if r['action']=='remove' and '2015'<=r['date']<'2026']
payload = dict(sources=receipt,offsets=offsets, unit='adj_close rebased to first valid observation',events=events)
(BASE/'events.json.gz').write_bytes(gzip.compress(json.dumps(payload,allow_nan=False).encode(),mtime=0))
