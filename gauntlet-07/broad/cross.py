"""Optional cross-check against local SEC Companyfacts records."""
import json,sys
from datetime import date
from source import *
def main():
    grouped=defaultdict(list)
    for v in read('history'):grouped[v['cik']].append(v)
    out={}
    for c,values in sorted(grouped.items()):
        f=Path('/tmp/gauntlet03-sec')/c
        if not f.exists():continue
        d=json.loads(f.read_bytes())
        assert str(int(d['cik']))==c
        obs=defaultdict(lambda:defaultdict(set))
        for t in TAGS:
            for a in d['facts'].get('us-gaap',{}).get(t,{}).get('units',{}).get('USD',[]):
                if a['form']!='10-K' or a['fp']!='FY' or a['val']==None:continue
                if 'start'in a and not 348<=(date.fromisoformat(a['end'])-date.fromisoformat(a['start'])).days<=380:continue
                obs[a['accn']][t].add((a['end'],a['val']/1e6))
        for r in values:
            ar={}
            for t,marks in obs[r['id']].items():
                vals={v for dt,v in marks if abs((date.fromisoformat(dt)-date.fromisoformat(r['end'])).days)<=22}
                if len(vals)==1:ar[t]=next(iter(vals))
            if ar:out[r['id']]=ar
    save('cross',out)
    print(len(out))
if __name__=='__main__':main()
