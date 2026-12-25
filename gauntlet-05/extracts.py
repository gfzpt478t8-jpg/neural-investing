import sys,json
from pathlib import Path
sys.path.insert(0,'extraction')
from panel import make
from statements import extract
from annual import process
from fetch import read,cached
annual={};x={}
for folder,y in [('forward',2026),('fresh',2024)]:
 for r in read(folder+'/pool.json'):
    c=int(r['cik']);t=r['ticker']
    if not cached(c).exists():print(t,'missing');continue
    facts=read(cached(c));assert int(facts['cik'])==c
    row=make(extract(facts),y,t,c)
    print(y,t,row['end'],row['filed'],*[round(row[k],2)if row[k] else '-'for k in ['sales','prior_sales','ebit','shares','cash','debt']])
    x[f'{y}-{t}']=row
    annual[str(c)]=list(process(c,t))
Path('statements.json').write_text(json.dumps(x))
Path('reports.json').write_text(json.dumps(annual))
