"""Diagnostic: distinguish widespread selling from rotations into new or larger positions."""
from signals import load
from sources import cache,P
import json,gzip
from collections import Counter

def additions(y):
    d=json.load(gzip.open(cache/f'{y}.json.gz'))
    bought=Counter()
    for k,(_,a,b,h) in d['securities'].items():
        split=d['splits'].get(k,1)
        if not b and not a:continue
        for c,(x,z) in h.items():
            bought[c]+=max(0,z-x*split)*(a/split if a else b)
    return {c:round(bought[c],3) for c in load(f'panel{y}.json.gz')['stats']}
if __name__=='__main__':
    data={y:additions(y) for y in (2013,2026)}
    (P/'added.json').write_text(json.dumps(data,sort_keys=True,separators=(',',':')))
