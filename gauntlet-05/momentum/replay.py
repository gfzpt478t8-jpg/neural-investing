"""Offline close-to-close momentum and monthly gross returns, adjusted for distributions."""
import json,math
from pathlib import Path
base=Path(__file__).resolve().parent
def read(k):return json.loads((base/(k+'.json')).read_text())
def save(k,data):(base/(k+'.json')).write_text(json.dumps(data,indent=1,allow_nan=False))
def adjusted(x):
    if not x or None in x['marks']:return None
    d=x['dates'];assert d==sorted(d) and len(d)==len(x['marks'])
    v=[s*(x.get('ratio',1) if t[:7]>=x.get('splitMonth','')else 1)+(x.get('cash',0)if t[:7]>=x.get('cashMonth','')else 0)for t,s in zip(d,x['marks'])]
    return [b/a for a,b in zip(v,v[1:])]
def main():
 raw=read('marks');panel={};monthly={};res={}
 for k,x in raw.items():
    y=k[:4];a,b=x['period']
    assert b[:7]==y+'-11' and a[:7]==str(int(y)-1)+'-12'
    q=x['momentum'];h=x['holding']
    m=adjusted(q)
    panel[k]=dict(ticker=x['ticker'],start=a,end=b,mom=m[0]-1 if m else None,**({i:v for i,v in q.items()if i!='dates'}if q else {'note':'No verified complete close-to-close interval'}))
    factors=adjusted(h);monthly[k]=factors
    if factors:
        assert len(factors)==12 and h['dates'][0][:7]==y+'-12' and h['dates'][-1][:7]==str(int(y)+1)+'-12'
        if x['observed']is not None:
            res[k]=math.prod(factors)-x['observed']
            assert abs(res[k])<.005,(k,res[k])
 for name,ls in [('mom',[k for k in panel if panel[k]['mom']==None]),('monthly',[k for k in monthly if monthly[k]==None])]:print(name,len(ls),'missing',ls)
 print('annual checks',len(res),'max residual',max(map(abs,res.values())))
 save('panel',panel);save('monthly',monthly);save('residuals',res)
if __name__=='__main__':main()
