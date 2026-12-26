"""Optional online refresh. Offline replay uses the included compressed extracts."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import gzip
import json
import re
import subprocess
import threading
import time

ROOT = Path(__file__).resolve().parent
TERMS = re.compile(
    'impair|restructur|writedown|writeoff|exitordisposal|exitcost|abandonment|'
    'OperatingIncomeLoss$|^Revenue|^SalesRevenueNet', re.I
)
GATE = threading.Lock()
last_request = 0.0


def save(name: str, data: dict) -> None:
    raw = json.dumps(data, separators=(',', ':'), sort_keys=True).encode()
    (ROOT / name).write_bytes(gzip.compress(raw, mtime=0))


def select() -> dict:
    snapshot = ROOT / 'selection.json.gz'
    if snapshot.exists():
        return json.loads(gzip.decompress(snapshot.read_bytes()))
    base = next(q for q in (ROOT.parents[1] / 'g09', ROOT.parents[1] / 'gauntlet-09')
                if (q / 'audit.json.gz').exists())
    rows = json.loads(gzip.decompress((base / 'audit.json.gz').read_bytes()))
    selection = {}
    for x in sorted(rows, key=lambda x: x['y']):
        info = {k: x[k] for k in ('ticker', 'cik', 'y', 's', 'm', 'end', 'filed')}
        selection.setdefault(x['annual'], info)
    save('selection.json.gz', selection)
    return selection


def download(url: str) -> bytes:
    global last_request
    for _ in range(2):
        with GATE:
            time.sleep(max(0, last_request + .21 - time.monotonic()))
            last_request = time.monotonic()
        result = subprocess.run(['curl', '-fsSL', '--max-time', '35', url], stdout=subprocess.PIPE)
        if result.returncode == 0:
            return result.stdout
    raise RuntimeError(url)


def fetch(item: tuple[str, set[str]]) -> tuple[str, dict]:
    cik, accessions = item
    url = f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json'
    raw = download(url)
    company = json.loads(raw)
    assert int(company['cik']) == int(cik)
    facts = defaultdict(list)
    for tag, entry in company['facts'].get('us-gaap', {}).items():
        if not TERMS.search(tag):
            continue
        for row in entry['units'].get('USD', []):
            if row.get('accn') not in accessions or row.get('form') != '10-K' or not row.get('start'):
                continue
            facts[row['accn']].append([tag, row['start'], row['end'], row['filed'], row['val']/1e6])
    return cik, dict(url=url, sha256=sha256(raw).hexdigest(), facts=facts)


if __name__ == '__main__':
    by_cik = defaultdict(set)
    for accession, x in select().items():
        by_cik[x['cik']].add(accession)
    with ThreadPoolExecutor(12) as pool:
        save('source.json.gz', dict(pool.map(fetch, by_cik.items())))
