"""Rebuild charge disclosures from accession-locked SEC Companyfacts extracts, USD millions."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import gzip
import json
import math

ROOT = Path(__file__).resolve().parent
IMPAIRMENT = frozenset("""
    AssetImpairmentCharges OtherAssetImpairmentCharges TangibleAssetImpairmentCharges
    GoodwillImpairmentLoss GoodwillAndIntangibleAssetImpairment
    ImpairmentOfLongLivedAssetsHeldForUse ImpairmentOfLongLivedAssetsToBeDisposedOf
    ImpairmentOfIntangibleAssetsExcludingGoodwill ImpairmentOfIntangibleAssetsFinitelived
    ImpairmentOfIntangibleAssetsIndefinitelivedExcludingGoodwill
    ImpairmentOfOilAndGasProperties OperatingLeaseImpairmentLoss
""".split())
RESTRUCTURING = frozenset("""
    RestructuringCharges RestructuringCosts RestructuringAndRelatedCostIncurredCost
""".split())


def days(end: str, start: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


def extract(accession: str, x: dict, rows: list) -> dict:
    cik = x['cik']
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace('-', '')}/{accession}.txt"
    periods = set()
    for tag, start, end, filed, value in rows:
        if filed != x['filed'] or filed > f"{x['y']}-12-20":
            continue
        if not (340 <= days(end, start) <= 380 and abs(days(end, x['end'])) <= 18):
            continue
        if tag == 'OperatingIncomeLoss' and math.isclose(value, x['s'] * x['m'], abs_tol=0.000001):
            periods.add((start, end))
    period = next(iter(periods)) if len(periods) == 1 else None
    tags = defaultdict(set)
    for tag, start, end, filed, value in rows:
        if (start, end) == period and filed == x['filed'] and tag in IMPAIRMENT | RESTRUCTURING:
            tags[tag].add(value)
    # Components and totals overlap. Never sum them or infer zero from missing disclosures.
    evidence = {k: min(v) for k, v in tags.items() if len(v) == 1 and min(v) > 0}
    imp = max((v for k, v in evidence.items() if k in IMPAIRMENT), default=None)
    res = max((v for k, v in evidence.items() if k in RESTRUCTURING), default=None)
    kind = 'impairment' if imp else 'restructuring' if res else None
    return dict(cik=cik, ticker=x['ticker'], y=x['y'], filed=x['filed'], end=x['end'],
                covered=bool(period), period=period, charge=imp or res, type=kind, impairment=imp,
                restructuring=res, evidence=evidence, conflicts=sorted(k for k in tags if len(tags[k]) > 1),
                url=url)


if __name__ == '__main__':
    selection = json.loads(gzip.decompress((ROOT / 'selection.json.gz').read_bytes()))
    source = json.loads(gzip.decompress((ROOT / 'source.json.gz').read_bytes()))
    data = {a: extract(a, x, source[x['cik']]['facts'].get(a, [])) for a, x in selection.items()}
    (ROOT / 'data.json').write_text(json.dumps(data, sort_keys=True, separators=(',', ':')) + '\n')
    print(len(source), 'CIKs,', len(data), '10-Ks,', sum(r['covered'] for r in data.values()), 'covered')
    print('Ambiguous tags', Counter(k for r in data.values() for k in r['conflicts']))
    for key in ('impairment', 'restructuring'):
        events = [r for a, r in data.items() if (r[key] or 0) >= .02 * selection[a]['s']]
        print(key, len(events), 'large events across', len({r['cik'] for r in events}), 'CIKs')
