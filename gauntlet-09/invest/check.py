"""Cross-check a fixed sample against the exact filing in SEC Companyfacts."""
from pathlib import Path
from datetime import date
from collections import Counter
import urllib.request,sys,time,json
from fetch import load,save,P
ciks='320193 789019 1018724 1000697 80424 1045810 34088 2488 200406 21344 773840 101829 93410 796343 78003 63908 909832 104169 1014473 1001250 1011006'.split()
def collect(source,cache):
    out={}
    for c in ciks:
        path=cache/c if cache else None
        if path and path.is_file():facts=load(path)
        else:
            time.sleep(.5)
            facts=json.load(urllib.request.urlopen('https://data.sec.gov/api/xbrl/companyfacts/CIK%010d.json'%int(c)))
        for a,b in source.items():
            if b['cik']!=c:continue
            val={}
            for tags in b['tags'].values():
                for t in tags:
                    raw=facts['facts']['us-gaap'].get(t,{}).get('units',{}).get('USD',[])
                    x={v['val']/1e6 for v in raw if v['accn']==a and abs((date.fromisoformat(v['end'])-date.fromisoformat(b['end'])).days)<18 and ('start' not in v or abs((date.fromisoformat(v['end'])-date.fromisoformat(v['start'])).days-365)<18)}
                    if len(x)==1:val[t]=next(iter(x))
            if val:out[a]=val
    return out

if __name__=='__main__':
    source=load(P/'data.json.gz')
    annual={x['id']:x for x in load(P.parent/'sec/panel.json.gz')}
    coverage=load(P.parent/'sec/coverage.json')['quarters']
    quarters=load(P/'source.json.gz')
    assert set(source)==set(load(P/'selection.json.gz'))
    for q,r in quarters.items():
        assert coverage[q]['sha256']==r['sha256']
        for k,v in r['facts'].items():
            b=annual[k]
            assert all(source[k][f]==b[f] for f in ('cik','end','filed'))
            assert abs(v['OperatingIncomeLoss']-b['s']*b['m'])<1e-5
            z=source[k]
            if z['ic'] is not None:
                assert abs(z['ic']+z['cash']-z['debt']-z['equity'])<1e-5
                assert z['debtScope'] not in ['absent','currentOnly']
    archive=P/'verification.json.gz'
    if len(sys.argv)>1:
        save(archive,collect(source,Path(sys.argv[1])if sys.argv[1]!='--download'else None))
    counts=Counter()
    for a,v in load(archive).items():
        r=source[a]
        for k,tags in r['tags'].items():
            if r[k]is None:continue
            if any(t not in v for t in tags):counts['unavailable']+=1;continue
            assert tags and abs(r[k]-sum(v[t]for t in tags))<1e-5,(a,k,r[k],tags,v)
            counts[k]+=1
    print(len(source),len(load(archive)),counts,sum(counts.values())-counts['unavailable'])
