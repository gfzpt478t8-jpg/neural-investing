"""Rebuild available guidance pairs from original filing amounts in USD millions."""
from datetime import date
from pathlib import Path
import gzip,json
from collections import Counter
ROOT=Path(__file__).resolve().parent
def read(name):return json.loads(gzip.decompress((ROOT/name).read_bytes()))
def write(name,obj):(ROOT/name).write_bytes(gzip.compress(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode(),mtime=0))

def match():
    yield from read('original.json.gz')
    previous={}
    for x in sorted(read('supplement.json.gz')+read('bridge.json.gz'),key=lambda x:x['date']):
        t=x['ticker']
        if x['status']!='quarter':continue
        p=previous.get(t)
        previous[t]=x
        if not p or not p.get('mid') or not x.get('actual'):continue
        days=(date.fromisoformat(x['date'])-date.fromisoformat(p['date'])).days
        if not 62<=days<=122 or max(p['filed'],p['date'])>=min(x['filed'],x['date']):continue
        yield dict(**{k:x[k]for k in ('ticker','date','filed','accession','actual')},
                   **{'forecast_'+k:p[k]for k in ('date','filed','accession')},mid=p['mid'])
if __name__=='__main__':
    rows=list(match())
    print('Management pairs',len(rows),Counter(r['ticker']for r in rows))
    assert len(set(r['accession']for r in rows))==len(rows)
    write('pairs.json.gz',rows)
