"""Conservative dual-price linkage. Ambiguous corporate actions abstain."""
import json,gzip,re
from collections import defaultdict, Counter
from pathlib import Path
from statistics import median

P=Path(__file__).resolve().parent
cache=P.parent/'cache13'
def read(p):
    p=P/p
    return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
def norm(s):
    return re.sub('[^A-Z0-9]','',re.sub(r'\b(INC|INCORPORATED|THE|CORP|CORPORATION|CO|GROUP|COMPANY|HLDGS|HOLDINGS|COM|NEW|LTD|DE|PLC|DEL|COMMON|STOCK)\b','',s.upper()))
def pick(r,d,name,known):
    if r['split'] not in (1,2,4):return
    q=r['q2']*r['split'],r['q3']
    hits=[]
    for k,(names,a,b,positions) in d.items():
        if len(k)!=9 or not a or not b:continue
        if abs(a/q[0]-1)>.006 or abs(b/q[1]-1)>.006:continue
        n=norm(name)
        if known.get(k) in (r['ticker'],r['label']) or any(
            norm(s)==n or (len(n)>=4 and norm(s)[:4]==n[:4]) or
            (len(r['ticker'])>=3 and s.upper()==r['ticker']) for s in names):
            hits.append(k)
    if len(hits)==1:return hits[0]

def build():
    market=read('market.json')
    audit={(r['y'],r['cik']):r for r in read('../gauntlet-09/audit.json.gz') if not r['virgin']}
    names={r['id']:r['name'] for r in read('../gauntlet-09/sec/panel.json.gz')}
    known=read('../gauntlet-09/cusips.json')
    out={}
    for y in range(2014,2025):
        d=read(cache/f'{y}.json.gz')
        sec=d.pop('securities')
        rows=[]
        for r in market:
            if r['y']!=y:continue
            a=audit[y,r['cik']]
            name=names[a['annual']]
            k=pick(r,sec,name,known)
            if not k:continue
            variants,p2,p3,h=sec[k]
            if len(h)<3:continue
            rows.append(dict(cik=r['cik'],name=name,ticker=r['ticker'],cusip=k,p2=p2,p3=p3,
                             variants=variants[:4],shares=h))
        cnt=Counter(r['cusip'] for r in rows)
        d['rows']=[r for r in rows if cnt[r['cusip']]==1]
        print(y,len(d['rows']),len(set(c for r in rows for c in r['shares'])),flush=True)
        out[y]=d
    Path('panel.json.gz').write_bytes(gzip.compress(json.dumps(out,separators=(',',':'),sort_keys=True).encode(),mtime=0))
if __name__=='__main__':build()
