"""Rebuild compact issuer identities and provider snapshots from G09/G13 and FormThirteen."""
from pathlib import Path
import json,gzip,subprocess
P=Path(__file__).resolve().parent
def read(n):
    return json.load((gzip.open if n.endswith('.gz') else open)(P/n))
def save(n,d):
    (P/n).write_bytes(gzip.compress(json.dumps(d,sort_keys=True,separators=(',',':')).encode(),mtime=0))
def key(r):
    return r['y'],r['cik']
if __name__=='__main__':
    ids={a for q in read('annual.json.gz').values() for a in q['facts']}
    meta={r['id']:[r['cik'],r['filed'],r['end']] for r in read('../gauntlet-09/sec/panel.json.gz') if r['id'] in ids}
    assert ids==meta.keys()
    links={(int(y),r['cik']):r['cusip'] for y,g in read('../gauntlet-13-flow/panel.json.gz').items() for r in g['rows']}
    save('identity.json.gz',dict(meta=meta,rows=[[r['y'],r['cik'],r['cap'],r['industry'],links.get(key(r))] for r in read('../gauntlet-09/universe.json.gz')]))
    data={}
    for y in range(2014,2025):
        url=f'https://formthirteen.com/api/v1/edgar/forms/13f/holdings/0000732905/{y}-Q2/{y}-Q3'
        path=P.parent/f'cache15/tb{y}.json'
        path.parent.mkdir(exist_ok=True)
        if not path.exists():subprocess.run(['curl','-fsSL',url,'-o',str(path)],check=True)
        data[y]=dict(url=url,**json.loads(path.read_bytes()))
    save('form13.json.gz',data)
