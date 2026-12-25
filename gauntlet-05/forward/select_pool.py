"""Reproduce the 2026-12-20 cohort from frozen Q3 manager information."""
from pathlib import Path
import json
from collections import Counter
ROOT=Path(__file__).parent
def read(n):return json.loads((ROOT/(n+'.json')).read_text())
def save(n,d):(ROOT/(n+'.json')).write_text(json.dumps(d,indent=1)+'\n')
def rank(snapshots):
    tally={};providers=Counter();skips={}
    for c in read('managers'):
        z=snapshots[c]
        if not z.get('top'):
            skips[c]=z.get('reason','Empty original')
            continue
        assert z['filing']['cik']==c and z['filing']['form']=='13F-HR' and '2026-10-01'<=z['filing']['filedDate']<='2026-12-20'
        providers['FormThirteen' if 'formthirteen.com' in z['source'] else 'SEC original']+=1
        assert z['top']==sorted(z['top'], key=lambda x:(-x[3],x[0]))[:10]
        for i,(cu,issuer,kind,value,shares) in enumerate(z['top']):
            row=tally.setdefault(cu,dict(cusip=cu,name=issuer,kind=kind,votes=0,points=0,managers=[]))
            assert value>0 and shares>0 and c not in row['managers']
            row['votes']+=1;row['points']+=10-i;row['managers'].append(c)
    arr=sorted(tally.values(),key=lambda r:(-r['votes'],-r['points'],r['cusip']))
    taken=set();out=[]
    for r in arr:
        code=r['cusip'][:6]
        if code in taken:continue
        taken.add(code);out.append(r)
        if len(out)==20:break
    return out,dict(asof='2026-12-20',quarter='2026-Q3',counts=dict(providers),unavailable=skips,distinct_cusips=len(tally))
def main():
    out,cov=rank(read('snapshots'));lookup=read('symbols')
    assert len(out)==20
    for r in out:r.update(lookup[r['cusip']])
    save('pool',out);save('coverage',cov)
if __name__=='__main__':main()
