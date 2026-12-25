"""Audit quarterly coverage, IDs, financial facts and dates against archived G05 filings."""
from pathlib import Path
from datetime import date
from collections import Counter
import gzip,json,math
from pull import ROOT,Q
panel=json.loads(gzip.decompress((ROOT/'panel.json.gz').read_bytes()))
coverage=json.loads((ROOT/'coverage.json').read_text())
assert not coverage['absent'] and set(coverage['quarters'])==set(Q)
assert len(panel)==coverage['accepted']==len(set((r['cik'],r['end'])for r in panel))
idx={r['id']:r for r in panel}
assert len(idx)==len(panel)
for r in panel:
    assert date.fromisoformat(r['filed'])>date.fromisoformat(r['end'])
    assert r['s']>0 and math.isfinite(r['m']) and math.isfinite(r['s'])
    assert 0<r['industry']<100 and not 60<=r['industry']<70
matched=0
for old in json.loads((ROOT.parent/'baseline'/'forecasts.json').read_text()):
    if old['id'] not in idx:continue
    r=idx[old['id']]
    assert r['industry']==old['industry'] and r['cik']==old['cik']
    assert math.isclose(r['m'],old['m']) and math.isclose(r['s'],old['s'])
    matched+=1
assert matched>0
print(dict(facts=len(idx),matched_baseline=matched,non_december=sum(not r['end'].endswith('-12-31')for r in panel),oldest=min(r['filed'] for r in panel),latest=max(r['filed'] for r in panel)))
