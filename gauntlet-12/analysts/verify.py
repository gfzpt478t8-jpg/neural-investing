"""Offline by default. Optionally compare dates to the raw news CSV inside k.zip."""
import csv
import gzip
import io
import json
import sys
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parent
seen={}
for key,count,n in [('eps',2617,2597),('targets',3094,2340),('ratings',13344,12039)]:
    rows=json.loads(gzip.decompress((ROOT/(key+'.json.gz')).read_bytes()))
    assert len(rows)==len({r['source']for r in rows})==count
    assert len({(r['date'],r['ticker']) for r in rows})==n
    for r in rows:
        day=datetime.fromisoformat(r['published']).astimezone(ZoneInfo('America/New_York'))
        assert r['date']==day.date().isoformat()
        assert '2012-01-01'<=r['date']<='2020-06-05' and r['direction'] in (-1,1)
        if key!='ratings':
            assert (r['new']-r['old'])*r['direction']>0
        if key=='targets':
            assert 0<max(r['old'],r['new'])<=1.5*min(r['old'],r['new'])
        if key=='eps':
            assert r['quarter'] in ('Q1','Q2','Q3','Q4')
        stamp=(r['ticker'],r['date'])
        assert seen.setdefault(str(r['source']),stamp)==stamp
    print(key,count,'records across',n,'distinct stock dates')
if len(sys.argv)>1:
    matched=set()
    with ZipFile(sys.argv[1])as archive, archive.open('raw_analyst_ratings.csv')as f:
        for x in csv.reader(io.TextIOWrapper(f, encoding='utf8')):
            if not x or x[0]not in seen:continue
            assert len(x)==6 and seen[x[0]]==(x[-1],x[-2][:10])
            matched.add(x[0])
    assert len(matched)==18648 and len(seen)==18654
    print(len(matched),'unique rows matched raw news dates and symbols,',len(seen)-len(matched),'unavailable in raw CSV parse')
