from inputs import get,save
from pathlib import Path
import json
d=get('results.json')
for group in d.values():group.pop('monthly')
data=get('evaluated.json.gz')
rows=[[round(v,6)if type(v)==float else v for v in [r['y'],r['ticker'],r['virgin'],r['discount'],r['ronic'],r['years'],r['g10'][1],r['m10'][1],r['realG'],r['realM'],*r['v10'],r['factor']-1,r['observed']]]for r in data]
s=Path('view.html').read_text().replace('__HELPERS__',Path('helpers.js').read_text())
for tag,value in [('D',d),('F',get('fits.json')),('R',rows),('B',get('speed.json')),('S',get('simulation.json'))]:
 s=s.replace('__'+tag+'__',json.dumps(value,separators=(',',':'),allow_nan=False))
Path('Neural-Investing-10.html').write_text(s)
