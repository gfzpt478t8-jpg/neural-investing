"""Reproduce the G05 annual peer input screen independently. Pass restored repository root."""
import json,sys
from pathlib import Path
P=Path(__file__).resolve().parent
repo=Path(sys.argv[1])
rows=json.loads((P/'new.json').read_text())
annual={}
for y in range(2015,2024):
    annual[y]=set()
    path=repo/'gauntlet-05'/'broad'/f'{y}.json'
    for r in json.loads(path.read_text())['rows']:
        sic=int(r['sic'] or 0)
        if not sic or 6000<=sic<7000 or 'OperatingIncomeLoss' not in r:continue
        tags=('Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax')
        if next((r[k] for k in tags if k in r),0)>0:annual[y].add(str(int(r['cik'])))
train=set().union(*(annual[y]&annual[y+3] for y in range(2015,2021)))
allold=set().union(*annual.values())
assert not any(r['cik'] in train for r in rows)
peers=sorted(r['ticker'] for r in rows if r['cik'] in allold)
(P/'oldpeers.json').write_text(json.dumps(peers))
print('Historical annual peer exclusions:',peers)
