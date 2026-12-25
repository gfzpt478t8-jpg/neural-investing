"""Recompute close-to-close monthly gross returns, omitting unverified paths."""
import json,math
from pathlib import Path
base=Path(__file__).resolve().parent
def read(k):return json.loads((base/(k+'.json')).read_text())
def save(k,data):(base/(k+'.json')).write_text(json.dumps(data,indent=1,allow_nan=False))
def adjusted(x):
    if not x or None in x['marks']:return None
    d=x['dates'];assert d==sorted(d) and len(d)==len(x['marks'])
    v=[s*math.prod(1+a/b for dt,(a,b) in x.get('reinvest',{}).items()if t[:7]>=dt)*(x.get('ratio',1) if t[:7]>=x.get('splitMonth','')else 1)+(x.get('cash',0)if t[:7]>=x.get('cashMonth','')else 0)+sum(z for m,z in x.get('dist',{}).items()if t[:7]>=m)for t,s in zip(d,x['marks'])]
    assert min(v)>0
    return [b/a for a,b in zip(v,v[1:])]
def main():
 raw=read('marks');out={};res={}
 for k,x in raw.items():
    y=k[:4];a,b=x['period']
    assert b[:7]==y+'-11' and a[:7]==str(int(y)-1)+'-12'
    q=x['momentum'];h=x['holding']
    if q:assert q['dates']==[a,b]
    m=adjusted(q)
    factors=adjusted(h)
    if factors:
        assert len(factors)==12 and h['dates'][0][:7]==y+'-12' and h['dates'][-1][:7]==str(int(y)+1)+'-12'
        err=math.prod(factors)-x['observed']
        if abs(err)>=.005:
            print('Excluded path',k,err);factors=None
        else:res[k]=err
    out[k]=dict(ticker=x['ticker'],mom=m[0]-1 if m else None,monthly=factors,error=res.get(k))
 assert len(out)==527
 for name in ['mom','monthly']:
    ls=[k[:4]+v['ticker'] for k,v in out.items()if v[name] is None];print(name,len(ls),'missing',ls)
 print('annual checks',len(res),'max residual',max(map(abs,res.values())))
 save('data',out)
if __name__=='__main__':main()
