"""March signal-date raw Close from the exact SPY session, without filling gaps."""
from pathlib import Path
from zipfile import ZipFile
from math import isfinite
import gzip
import hashlib
import json

P = Path(__file__).resolve().parent
YEARS = tuple(map(str, range(2015, 2020)))


def extract():
    path = P.parent / 'cache19/stock.zip'
    with gzip.open(P.parent / 'gauntlet-18-recovery/prices.json.gz') as f:
        source = json.load(f)
    with path.open('rb') as f:
        digest = hashlib.file_digest(f, 'sha256').hexdigest()
    assert digest == source['sources']['https://www.kaggle.com/datasets/jacksoncrow/stock-market-dataset']
    prices = {}
    with ZipFile(path) as z:
        spy = z.read('etfs/SPY.csv').splitlines()[1:]
        sessions = [r[:10].decode() for r in spy if float(r.split(b',')[6]) > 0]
        dates = {y: max(d for d in sessions if y+'-03-01' <= d <= y+'-03-25') for y in YEARS}
        assert dates == dict(zip(YEARS, ('2015-03-25', '2016-03-24', '2017-03-24', '2018-03-23', '2019-03-25')))
        needles = {y: b'\n'+d.encode()+b',' for y,d in dates.items()}
        for name in z.namelist():
            if not name.startswith('stocks/') or not name.endswith('.csv'):
                continue
            ticker = Path(name).stem
            raw = z.read(name)
            assert raw.split(b'\n',1)[0].split(b',')[4] == b'Close'
            marks = {}
            for y,needle in needles.items():
                i = raw.find(needle)
                if i < 0:
                    continue
                row = raw[i+1:i+256].split(b'\n',1)[0].split(b',')
                assert row[0].decode() == dates[y] and raw.find(needle, i+1) < 0
                if b'null' in (row[4],row[6]):
                    continue
                price, volume = float(row[4]), float(row[6])
                if isfinite(price) and price > 0 and volume > 0:
                    marks[y] = price
            if marks:
                assert ticker not in prices
                prices[ticker] = marks
    print(digest, dates, len(prices), {y:sum(y in p for p in prices.values()) for y in YEARS})
    return dict(dates=dates, prices=prices)


if __name__ == '__main__':
    data = json.dumps(extract(),sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    (P/'marks.json.gz').write_bytes(gzip.compress(data,mtime=0))
