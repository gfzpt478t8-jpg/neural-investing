from pathlib import Path
import json
d={}
for key in ('primary','dow','diagnostics','breadth','berkshire','paper'):
    v=json.loads(Path(key+'.json').read_text())
    v.pop('panel',None)
    d[key]=v
payload=json.dumps(d,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
Path('Neural-Investing-05.html').write_text(Path('view.html').read_text().replace('/*DATA*/',payload))
