"""Add 10-Ks through the 2026 formation date from local SEC Companyfacts."""
import sys,json
sys.path.insert(0,'extraction')
from annual import process
from pathlib import Path
src=json.load(open('frozen/capital/annual.json'))
prior={a['accn']for a in src}
out=[]
for c,t in sorted({v['cik']:v['ticker']for v in src}.items()):
    out.extend(v for v in process(int(c),t)if v['accn']not in prior and v['filed']<='2026-12-20')
Path('update.json').write_text(json.dumps(out))
print([(r['ticker'],r['filed'])for r in out])
