"""Public broker action directions during the 90 calendar days strictly before cutoff."""
from bisect import bisect_left
from datetime import date,timedelta
from functools import lru_cache
import gzip,json
from pathlib import Path

@lru_cache(maxsize=1)
def _load():
    with gzip.open(Path(__file__).with_name('broker.json.gz'),'rt') as f:
        return json.load(f)['records']

def feature(ticker: str,cutoff: str) -> float | None:
    history=_load().get(ticker,())
    start=(date.fromisoformat(cutoff)-timedelta(days=90)).isoformat()
    recent=history[bisect_left(history,[start]):bisect_left(history,[cutoff])]
    return sum(row[1] for row in recent)/len(recent) if recent else None
