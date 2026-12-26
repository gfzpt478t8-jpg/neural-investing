"""Reconcile parsed 13Fs to the original SEC data, then retain only matched names."""
from sources import cache,P,ids
from quotes import select
from collections import Counter
import gzip,json
from holdings import valid_id

def reconcile(y,d):
    fin=json.loads((cache/'finance.json').read_bytes())
    passed={}
    for c in sorted(set(ids)):
        if c not in d['managers']:continue
        f=json.loads((cache/f'{y}-{c}.form').read_bytes())
        if 'holdings' not in f:continue
        prov=f['provenance']
        if any(len(prov[k])!=1 for k in ('q1Filings','q2Filings')):continue
        if not all(f'{y}-Q{i}-{c}' in fin for i in [2,3]):continue
        a,b=[fin[f'{y}-Q{i}-{c}'] for i in [2,3]]
        if [a[0],b[0]]!=d['managers'][c][1::2]:continue
        assert [prov[k][0]['accession'] for k in ('q1Filings','q2Filings')]==[a[0],b[0]]
        delta=Counter()
        for h in f['holdings']:
            if not h.get('putCall') and h['sshPrnamtType']=='SH':
                delta[h['cusip'].strip().upper()]+=h['deltaShares']
        counts={k:v[3][c] for k,v in d['securities'].items() if c in v[3]}
        keys=set(counts)|set(a[1])|set(b[1])|set(delta)
        errors=[k for k in keys if counts.get(k,[0,0])!=[a[1].get(k,0),b[1].get(k,0)] or b[1].get(k,0)-a[1].get(k,0)!=delta[k]]
        if errors:
            print('Excluded provider comparison',c,len(errors))
            continue
        passed[c]=dict(accessions=[a[0],b[0]],current=b[1],delta=dict(delta))
    return passed

def prepare(y):
    d=json.load(gzip.open(cache/f'{y}.json.gz'))
    paired=reconcile(y,d)
    assert paired
    allowed={c for c,s in d['stats'].items() if s['invalidPrior']<=.05 and s['invalidCurrent']<=.05
             and s['reliableValue']>.90 and s['exited']<.95 and s['current']>0}
    out=[];used=set()
    for r in select(y,d):
        k=r['cusip']
        names,p,q,positions=d['securities'][k]
        if not valid_id(k):continue
        h={c:v for c,v in positions.items() if c in allowed}
        if len(h)<5:continue
        used.update(h)
        out.append(dict(ticker=r['ticker'],cusip=k,p=p,q=q,ratio=d['splits'].get(k,1),h=h))
    data=dict(eligible=len(allowed),sources=d['sources'],positions=out,paired=paired,
              managers={c:d['managers'][c] for c in used|set(paired)},stats={c:d['stats'][c] for c in used})
    print(y,len(used),len(paired),len(out),len(used&set(paired)),sum(len(v['h']) for v in out))
    (P/f'panel{y}.json.gz').write_bytes(gzip.compress(json.dumps(data,separators=(',',':'),sort_keys=True).encode(),mtime=0))
if __name__=='__main__':
    for year in (2013,2026):prepare(year)
