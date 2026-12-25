import sys,json
from pathlib import Path
sys.path.insert(0,'extraction')
from panel import make
from statements import extract
from fetch import read,cached,batch
pool=read('extra/positions.json')
mapping={r['ticker']:r for r in pool if r['ticker'] not in 'WFC USB AXP GS BK MTB BAC JPM PNC C COF ALLY NU LSXMK STOR STNE TSM SU'.split()}
batch(mapping)
result={}
for t,v in mapping.items():
 c=v['cik']
 if not cached(c).exists():print(t,'not cached',flush=True);continue
 obs=extract(read(cached(c)))
 for a in pool:
    if a['ticker']!=t:continue
    y=a['year']-1
    row=make(obs,y,t,c)
    result[f'{y}-{t}']=row
    gaps=[k for k in ['sales','ebit','prior_sales','cash','debt','shares'] if row.get(k)==None]
    if gaps:print(y,t,gaps,flush=True)
Path('extra_facts.json').write_text(json.dumps(result))
