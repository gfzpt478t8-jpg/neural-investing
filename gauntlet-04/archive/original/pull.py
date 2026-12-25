"""Recover original SEC 13F-HR tables for the manager-year gaps in targets.txt."""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
from pathlib import Path
import re
import subprocess
import tempfile
import time
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent
CACHE = Path(tempfile.gettempdir()) / 'orig03'
SUBMISSIONS = 'https://data.sec.gov/submissions/'


def get(url: str, key: str) -> str:
    path = CACHE / key
    if not path.exists():
        time.sleep(0.55)
        response = subprocess.run(
            ['curl', '-fsSL', '--max-time', '45', '--retry', '2', url],
            check=True, stdout=subprocess.PIPE)
        path.write_bytes(response.stdout)
    return path.read_text(errors='replace')


def metadata(cik: str) -> list:
    filename = 'CIK' + cik + '.json'
    data = json.loads(get(SUBMISSIONS + filename, cik + '.json'))['filings']
    records = [(SUBMISSIONS + filename, data['recent'])]
    for older in data['files']:
        if older['filingTo'] >= '2014-10' and older['filingFrom'] < '2025':
            url = SUBMISSIONS + older['name']
            records.append((url, json.loads(get(url, older['name']))))
    return records


def aggregate(xml: str) -> list:
    grouped = {}
    for row in ET.fromstring(xml):
        def field(name):
            return (row.findtext('.//{*}' + name) or '').strip()
        if field('putCall') or field('sshPrnamtType') != 'SH':
            continue
        shares, value = int(field('sshPrnamt')), int(field('value'))
        if min(shares, value) <= 0:
            continue
        cusip = field('cusip')
        totals = grouped.setdefault(cusip, [cusip, field('nameOfIssuer'),
                                            field('titleOfClass'), 0, 0])
        totals[3] += value
        totals[4] += shares
    return sorted(grouped.values(), key=lambda row: (-row[3], row[0]))


def original(key: str, records: list) -> list:
    year, cik = key.split('-')
    matches = []
    for source, data in records:
        for i, form in enumerate(data['form']):
            if form != '13F-HR' or data['reportDate'][i] != year + '-09-30':
                continue
            date = data['filingDate'][i]
            if year + '-10-01' <= date <= year + '-12-20':
                matches.append((source, data['accessionNumber'][i], date,
                                data['primaryDocument'][i]))
    if not matches:
        return [key, 'no original', '', '', '', ' '.join(s for s, _ in records)]
    assert len(matches) == 1, (key, matches)
    source, accession, date, doc = matches[0]
    directory = f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{accession.replace("-", "")}/'
    index = get(directory + accession + '-index.htm', key + '.htm')
    paths = [p for p in re.findall(r'href="([^"]+\.xml)"', index, re.I)
             if 'primary_doc' not in p.lower() and '/xsl' not in p.lower()]
    assert len(paths) == 1 and accession.replace('-', '') in paths[0], paths
    url = 'https://www.sec.gov' + paths[0]
    rows = aggregate(get(url, key + '.xml'))
    filing = dict(cik=cik, accession=accession, form='13F-HR', filedDate=date,
                  primaryDocUrl=directory + doc)
    result = dict(source=url, filing=filing, n=len(rows), top=rows[:10])
    (ROOT / (key + '.json')).write_text(json.dumps(result, indent=1) + '\n')
    return [key, 'usable' if rows else 'empty', accession, date, len(rows), source]


if __name__ == '__main__':
    CACHE.mkdir(exist_ok=True)
    gaps = (ROOT / 'targets.txt').read_text().splitlines()
    ciks = sorted({k[5:] for k in gaps})
    with ThreadPoolExecutor(4) as executor:
        sources = dict(zip(ciks, executor.map(metadata, ciks)))
        audit = list(executor.map(lambda k: original(k, sources[k[5:]]), gaps))
    with (ROOT / 'audit.csv').open('w', newline='') as stream:
        writer = csv.writer(stream)
        writer.writerow(['year-cik','status','accession','filed','eligible_cusips','metadata_urls'])
        writer.writerows(audit)
