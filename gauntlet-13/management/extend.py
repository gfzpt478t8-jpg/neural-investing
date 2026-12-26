"""Obtain 2026 releases through September for the original six G12 companies."""
from pull import FIRMS,CACHE,ThreadPoolExecutor,history,release,json
FIRMS.clear()
FIRMS.update(NVDA=1045810,AMD=2488,INTC=50863,QCOM=804328,TXN=97476,MU=723125)
with ThreadPoolExecutor(8)as pool:
 rows=[x for part in pool.map(history,FIRMS)for x in part if '2026-01-01'<=x['filed']<'2026-10-01']
 (CACHE/'index.json').write_text(json.dumps(rows))
 list(pool.map(release,rows))
# Reuse G12 parser in the separate document cache. Bridge to the last 2025 outlook.
from pathlib import Path
from replay import write
import shutil,subprocess,re,sys
source=Path(sys.argv[2]) # gauntlet-12/guidance
shutil.copyfile(source/'parse.py',CACHE/'parse.py')
subprocess.run([sys.executable,str(CACHE/'parse.py'),str(CACHE)],check=True)
old=json.loads((source/'extract.json').read_text())
bridge=[max((r for r in old if r['ticker']==t and r['status']=='quarter'),key=lambda r:r['date']) for t in FIRMS]
for x in json.loads((CACHE/'extract.json').read_text()):
 if x['ticker']=='MU' and not x['low']:
  body=json.loads((CACHE/(x['accession']+'.json')).read_text())[0][1]
  m=re.search(r'Outlook Revenue \$([\d.]+) billion ± \$([\d.]+) billion',body)
  val,d=1000*float(m[1]),1000*float(m[2])
  x.update(low=val-d,high=val+d)
 bridge.append(x)
write('bridge.json.gz',[dict(x,mid=(x['low']+x['high'])/2) for x in bridge])
