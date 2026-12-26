"""Reconcile earnings-release sales totals with financeapis.dev series by fiscal end."""
import json
from pathlib import Path
from datetime import date
from collections import Counter
BASE=Path(__file__).parent
sources=json.loads((BASE.parent/'financeapis.json').read_text())
cases=json.loads((BASE/'pairs.json').read_text())
rows=[]
for r in cases:
 release=date.fromisoformat(r['date'])
 candidates=[a for a in sources[r['ticker']] if 0<(release-date.fromisoformat(a[0])).days<=75]
 assert len(candidates)<=1
 item=candidates[0] if candidates else None
 error=round(r['actual']-item[2]/1e6,6) if item else None
 state='missing' if item is None else 'equal' if error==0 else 'within USD 1m' if abs(error)<=1 else 'different'
 rows.append(dict(ticker=r['ticker'],accession=r['accession'],result=state,comparison=item,difference_usd_m=error))
print('Reported sales vs later financeapis.dev series',Counter(r['result'] for r in rows))
assert all(r['ticker']=='AMD' for r in rows if r['result'] in ('different','missing'))
(BASE/'checks.json').write_text(json.dumps({r['accession']:r for r in rows if r['result']!='equal'},indent=2,sort_keys=True)+'\n')
