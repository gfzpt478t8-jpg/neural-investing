from pathlib import Path
from inputs import get
import json
d=get('results.json')
for r in d.values():
 r.pop('monthly',None)
 for k,v in r['econ'].items():
  if type(v)==dict:v.pop('annual',None)
rows=[]
for r in get('audit.json.gz'):
 rows.append([round(x,6)if type(x)==float else x for x in [r[k]for k in 'y ticker virgin end m M need realM G needG realG factor exit'.split()]+[r.get('weight')]])
src=Path('view.html').read_text().replace('__HELPERS__',Path('helpers.js').read_text())
for tag,value in [('D',d),('F',get('fits.json')),('Q',get('checks.json')),('R',rows)]:
 src=src.replace('__'+tag+'__',json.dumps(value,separators=(',',':'),allow_nan=False))
Path('Neural-Investing-09.html').write_text(src)
