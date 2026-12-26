"""Run from restored repository root after python3 restore.py."""
import gzip,json,glob
def load(f):
    with (gzip.open(f) if f.endswith('.gz') else open(f)) as src:
        return json.load(src)
blocked=set(load('gauntlet-09/identity/blocked.json')['all'])
names=set()
def ingest(rows):
    for r in rows:
        if r.get('cik'):blocked.add(str(int(r['cik'])))
        if r.get('ticker'):names.add(r['ticker'])
        if r.get('label'):names.add(r['label'])
ingest([load(f) for f in glob.glob('gauntlet-01/data/*-revenue.json')])
names.update(open('gauntlet-01/universe.txt').read().split())
ingest([dict(ticker=k,cik=v) for k,v in load('gauntlet-02/ids.json').items()])
ingest(load('gauntlet-03/symbols.json').values())
for a in load('gauntlet-03/index/composition.json').values():names.update(a)
for group in ('berkshire','paper'):ingest(load('gauntlet-05/'+group+'.json')['positions'])
for f in ('gauntlet-06/securities.json','gauntlet-07/scores.json','gauntlet-08/prices/marks.json.gz','gauntlet-09/audit.json.gz'):
    ingest(load(f))
events=load('gauntlet-11/deletions/events.json.gz')['events']
ingest(events)
for row in events:names.update(row.get('controls',[]))
print(len(blocked),len(names))
flags=dict(market=sorted(blocked,key=int),ticker=sorted(names))
for f in ('gauntlet-05/allforecasts.json','gauntlet-06/forecasts.json.gz'):
    ingest(load(f))
from datetime import date
from collections import defaultdict
book=defaultdict(list)
pool={}
for r in load('gauntlet-09/sec/panel.json.gz'):
    c=r['cik']
    book[c].append(r)
    y=int(r['filed'][:4])+int(r['filed'][5:]>'09-30')
    if 2010<=y<=2023 and ((y,c) not in pool or pool[y,c]['end']<r['end']):pool[y,c]=r
for (y,c),r in pool.items():
    if r['s']>=50 and abs(r['m'])<=1:blocked.add(c)
flags['forecast']=sorted(blocked,key=int)
flags['raw']=sorted(blocked |set(book),key=int)
print(len(blocked),len(flags['raw']))
with open('exclude.json','w') as f:json.dump(flags,f,separators=(',',':'))
