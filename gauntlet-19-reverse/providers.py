"""Reconcile financeapis.dev get_13f_holdings(raw, topN=500) and FormThirteen."""
from collections import Counter, defaultdict
from pathlib import Path
import gzip
import json

ROOT = Path(__file__).resolve().parent
SOURCES = ('../gauntlet-17-veto/providers.json.gz',
           '../gauntlet-18-recovery/providers2018.json.gz', 'providers.json.gz')


def shares(rows):
    result = Counter()
    for cusip, count in rows:
        result[cusip.strip().upper()] += count
    return result


def compare(key, pair):
    year, manager = key.split('-')
    filed = pair['filings']
    cutoff = str(int(year)+1) + '-03-25'
    if any(r['filedDate'] > cutoff for r in filed + pair['provenance']):
        return 'late'
    if not filed or filed != pair['provenance']:
        return 'filingMismatch'
    if len(filed) != 1 or filed[0]['form'] != '13F-HR' or filed[0]['cik'] != manager:
        return 'ambiguous'
    if shares(pair['finance']) != shares(pair['form']):
        return 'shareMismatch'
    return 'matched'


def reconcile():
    counts = defaultdict(Counter)
    skipped = {}
    seen = set()
    for source in SOURCES:
        with gzip.open(ROOT / source) as f:
            data = json.load(f)
        assert not seen.intersection(data)
        seen.update(data)
        for key, pair in data.items():
            status = compare(key, pair)
            if status != 'matched':
                skipped[key] = status
                continue
            year = int(key[:4])+1
            counts[year].update(k for k, n in shares(pair['finance']).items() if n > 0)
    return dict(counts), {'matched': len(seen)-len(skipped), 'skipped': skipped,
                          'positions': sum(v.total() for v in counts.values())}


def votes():
    return reconcile()[0]


if __name__ == '__main__':
    test = dict(cik='0000000001', filedDate='2019-03-25', form='13F-HR')
    example = dict(filings=[test], provenance=[test], finance=[['abcd', 2]],
                   form=[['ABCD', 1], ['abcd', 1], ['old', 0]])
    key = '2018-0000000001'
    assert compare(key, example) == 'matched'
    assert compare(key, dict(example, form=[])) == 'shareMismatch'
    assert compare(key, dict(example, provenance=[])) == 'filingMismatch'
    assert compare('2017-0000000001', example) == 'late'
    counts, report = reconcile()
    assert sorted(counts) == list(range(2014, 2020))
    assert all(0 < n <= 8 for c in counts.values() for n in c.values())
    print(report)
