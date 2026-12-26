"""Rebuild from the restored Gauntlet 12 directory using python ratings/rebuild.py ../gauntlet-12."""
from collections import defaultdict
from datetime import datetime
import gzip,hashlib,json,sys
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parent
def sort_records(by):
    records=defaultdict(list)
    for (stock,d),rows in sorted(by.items()):
        votes={vote for k,vote,idx in rows}
        if len(votes)==1:
            records[stock].append([d,votes.pop(),sorted(f'{k}{idx}' for k,vote,idx in rows)])
    return dict(records)
def news(source):
    grouped=defaultdict(list)
    for name in ['ratings.json.gz','targets.json.gz','revisions.json']:
        data=source/'analysts'/name
        x=json.loads(gzip.decompress(data.read_bytes()) if name.endswith('.gz') else data.read_bytes())
        for r in x:
            t=datetime.fromisoformat(r['published'])
            assert t.tzinfo and str(t.astimezone(ZoneInfo('America/New_York')).date())==r['date']
            assert r['direction'] in (-1,1)
            grouped[r['ticker'],r['date']].append((name[:2],r['direction'],r['source']))
    return grouped
if __name__=='__main__':
    data=news(Path(sys.argv[1]))
    for t,d,v,i,stamp in json.loads((ROOT/'recent.json').read_text()):
        assert d==str(datetime.fromtimestamp(stamp, ZoneInfo('America/New_York')).date())
        data[t,d].append(('tt',v,i))
    records=sort_records(data)
    print(len(data),sum(map(len,records.values())),len(records))
    obj={'sources':{'tt':'TickerTick 2025-05-26 stock news','ra':'G12 broker rating','ta':'G12 target price revision','re':'G12 earnings revision'},'records':records}
    (ROOT/'broker.json.gz').write_bytes(gzip.compress(json.dumps(obj,separators=(',',':'),sort_keys=True).encode(),mtime=0))
