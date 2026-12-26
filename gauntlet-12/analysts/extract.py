"""Rebuild numeric news events. python extract.py <download-cache-directory>"""
import csv
import gzip
import io
import json
import re
import sys
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo
import duckdb

ROOT=Path(__file__).resolve().parent
NY=ZoneInfo('America/New_York')
SOURCES={
    'k.zip':('https://www.kaggle.com/api/v1/datasets/download/miguelaenlle/massive-stock-news-analysis-db-for-nlpbacktests',
             'bc3f451f02a32f61ab93e2d7dcaafa633702a83e91c74220ecf4145abbeb2e30'),
    'membership_intervals.parquet':('https://github.com/Johnbrick123/sp500-data/releases/download/data/membership_intervals.parquet',
              'a68fc79922980db6545d2d23e2e2ad8ac90c0a03072efeeb3dcbe1f73349998b')}
MONEY=r'\$(\(\d+(?:\.\d+)?\)|-?\d+(?:\.\d+)?)'
EPS=re.compile(r'\b(Q[1-4]) (Adj\. |Adjusted )?EPS '+MONEY+r' (Beats|Misses) '+MONEY+r' Est(?:imate|\.)',re.I)
PT=re.compile(r'\b(?:PT|Target) (from|to) '+MONEY+r' (to|from) '+MONEY+r'(?![\d%a-z]|\.\d|,\d)',re.I)
RATING=re.compile(r"^[A-Z][A-Za-z0-9 &.'/-]{1,39} (Upgrades|Downgrades) [^:;]{1,80}? to (?:Market Perform|Market Outperform|Market Underperform|Strong Buy|Buy|Hold|Sell|Outperform|Underperform|Overweight|Underweight|Equal[ -]Weight|Neutral|Sector Perform|Sector Outperform|Sector Underperform|Positive|Negative|Peer Perform)\b",re.I)

def number(s):
    return float(s.replace('(' ,'-').replace(')',''))

def classify(title):
    if re.search(r'\b(?:UPDATE|CORRECTION|RETRANSMISSION|CORRECTED|EARLIER|REPEAT|HEARING|SHARES|RECAP|OPTIONS?|RUMOU?R)\b',title,re.I):
        return
    m=EPS.search(title)
    if m:
        q,adj,actual,action,estimate=m.groups()
        old,new=number(estimate),number(actual)
        if (new-old)*(1 if action.lower()=='beats' else -1)>0:
            yield 'eps',dict(old=old,new=new,direction=1 if new>old else -1,quarter=q,adjusted=bool(adj))
    m=PT.search(title)
    if m and m[1].lower()!=m[3].lower() and len(PT.findall(title))==1:
        old,new=number(m[2]),number(m[4])
        if m[1].lower()=='to':old,new=new,old
        # Reject contrary direction and very large changes that may reflect splits or typos.
        words=re.findall(r'\b(raises?|raised|raising|increases?|increased|boosts?|lifts?|hikes?|lowers?|lowered|cuts?|trims?|slashes?|reduces?|reduced)\b',title[:m.start()],re.I)
        if not words:return
        up=words[-1].lower().startswith(('rais','increas','boost','lift','hike'))
        if (new>old)==up and new!=old and max(new,old)<=1.5*min(old,new):
            yield 'targets',dict(old=old,new=new,direction=1 if new>old else -1)
    m=RATING.search(title)
    if m:
        yield 'ratings',dict(direction=1 if m[1].lower()=='upgrades' else -1)

def read(cache):
    cache.mkdir(parents=True,exist_ok=True)
    for filename,(url,digest) in SOURCES.items():
        path=cache/filename
        if not path.exists():urllib.request.urlretrieve(url,path)
        assert sha256(path.read_bytes()).hexdigest()==digest
    labels=defaultdict(list)
    for ticker,s,e in duckdb.read_parquet(str(cache/'membership_intervals.parquet')).fetchall():
        if s.year<=2020 and (e is None or e.year>=2012):
            labels[ticker].append((str(s.date()),str(e.date()) if e else '9999'))
    matches=defaultdict(list)
    with ZipFile(cache/'k.zip') as archive, archive.open('analyst_ratings_processed.csv') as raw:
        rows=csv.reader(io.TextIOWrapper(raw,encoding='utf8'))
        assert next(rows)==['','title','date','stock']
        for row in rows:
            if len(row)!=4 or not row[0].isdigit():continue
            idx,title,timestamp,symbol=row
            if not ('2012'<=timestamp<'2020-06-06'):continue
            if 'EPS' not in title and not re.search(r'\b(?:PT|Target|Upgrades|Downgrades)\b',title,re.I):continue
            for key,fields in classify(title):
                matches[(key,timestamp[:10],title)].append((symbol,timestamp,idx,fields))
    for (key,day,title),hits in matches.items():
        if len(set(r[0]for r in hits))!=1:continue
        symbol,timestamp,idx,fields=min(hits,key=lambda hit:hit[1])
        if not any(s<=day<e for s,e in labels[symbol]):continue
        dt=datetime.fromisoformat(timestamp)
        if dt.tzinfo is None:continue
        t=dt.astimezone(NY)
        if t.date().isoformat()!=day:continue
        yield key,dict(ticker=symbol,date=day,published=t.isoformat(),source=int(idx),**fields),title

def write(cache):
    by=defaultdict(list)
    for key,r,title in read(cache):
        by[key].append(r)
    for key,records in by.items():
        records.sort(key=lambda r:(r['published'],r['ticker'],r['source']))
        print(key,len(records),len({r['ticker']for r in records}),Counter(r['date'][:4] for r in records))
        raw=json.dumps(records,separators=(',',':'),allow_nan=False).encode()
        (ROOT/(key+'.json.gz')).write_bytes(gzip.compress(raw,mtime=0))

if __name__=='__main__':write(Path(sys.argv[1]))
