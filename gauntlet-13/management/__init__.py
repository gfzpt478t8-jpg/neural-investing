"""Management revenue-guidance history available strictly before a decision."""
from datetime import date
import gzip,json
from pathlib import Path
from statistics import mean

def _read():
    rows={}
    for x in json.loads(gzip.decompress(Path(__file__).with_name('pairs.json.gz').read_bytes())):
        assert max(x['forecast_date'],x['forecast_filed'])<min(x['date'],x['filed'])
        available=max(x['date'],x['filed'])
        error=x['actual']/x['mid']-1
        rows.setdefault(x['ticker'],[]).append((available,max(-.2,min(.2,error))))
    return {k:sorted(v)for k,v in rows.items()}

_pairs=_read()

def feature(ticker:str,cutoff:str)->float|None:
    observed=[(d,e)for d,e in _pairs.get(ticker,()) if d<cutoff][-4:]
    if len(observed)<2:return None
    age=(date.fromisoformat(cutoff)-date.fromisoformat(observed[-1][0])).days
    return mean(e for _,e in observed) if age<=365 else None
