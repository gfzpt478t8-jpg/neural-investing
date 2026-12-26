"""Check 90-day boundaries and historical record selection."""
from pathlib import Path
from datetime import date,timedelta
from collections import Counter
import json
from __init__ import feature,_load

def verify():
    events=_load()
    recent=json.loads(Path(__file__).with_name('recent.json').read_text())
    assert all('2024-11-01'<=row[1]<'2025-05-26' for row in recent)
    assert len({r[3] for r in recent})==len(recent)
    count=0
    for symbol,history in events.items():
        assert sorted(set(v[0]for v in history))==[v[0]for v in history]
        for day,sign,ids in history:
            assert ids and sign in (-1,1)
            assert day<'2020-06-06' or '2024-11-01'<=day<'2025-05-26'
        for day,sign,ids in (history[0],history[-1]):
            for offset in (0,1,90,91):
                d=date.fromisoformat(day)+timedelta(days=offset)
                votes=[v for ts,v,ids in history if 0<(d-date.fromisoformat(ts)).days<=90]
                expected=sum(votes)/len(votes) if votes else None
                assert feature(symbol,str(d))==expected
                count+=1
    print(count,'window checks and',sum(map(len,events.values())),'stock-days verified')
if __name__=='__main__':verify()
