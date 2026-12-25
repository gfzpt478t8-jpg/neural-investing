from pathlib import Path
import sys,json
sys.path.insert(0,'extraction')
from panel import make
from statements import extract
from fetch import read,cached
ls=read('new/positions.json')
out={}
for c in sorted({r['cik']for r in ls}):
    obs=extract(read(cached(c)))
    for r in ls:
        if c!=r['cik']:continue
        y=r['year']-1;t=r['ticker']
        x=make(obs,y,t,c)
        out[f'{y}-{t}']=x
        miss=[k for k in ('sales','prior_sales','ebit','shares','cash','debt')if x[k]==None]
        if miss:print(y,t,miss)
Path('ttm.json').write_text(json.dumps(out))
