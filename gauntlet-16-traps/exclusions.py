from pathlib import Path
import json,gzip
P=Path(__file__).resolve().parent
def read(n):
    return json.load((gzip.open if n.endswith('.gz') else open)(P/n))
def save(n,x):
    (P/n).write_bytes(gzip.compress(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),mtime=0))
if __name__=='__main__':
    old=read('../gauntlet-12-industry/exclude.json')
    names=set(old['ticker'])
    ciks=set(old['market'])
    for f in ('12-industry/old.json','12-industry/new.json','14-flow/firms13.json','14-flow/firms26.json','09/universe.json.gz'):
        for r in read('../gauntlet-'+f):
            ciks.add(r['cik'])
            names.add(r['ticker'])
    names.update(read('../gauntlet-12-industry/oldpeers.json'))
    for g in read('../gauntlet-14-flow/event-results.json').values():
        if isinstance(g,dict):
            for r in g.values():
                if isinstance(r,dict):names.update(r.get('gross',{}))
    for event in read('../gauntlet-14-flow/events.json').values():
        names.update(event['positions'])
        ciks.update(str(int(r['cik'])) for r in event['positions'].values() if r.get('cik'))
    save('blocked.json.gz',dict(ticker=sorted(names),cik=sorted(ciks),forecast=old['forecast'],raw=old['raw']))
