"""Three-year, point-in-time nearest-neighbour operating distributions."""
from datetime import date
from collections import defaultdict, Counter
from pathlib import Path
from scipy.spatial import cKDTree
import gzip,json,numpy as np
def read(n):
    return json.loads(Path(n+'.json').read_text())
def save(n,d):
    Path(n+'.json').write_text(json.dumps(d,allow_nan=False,indent=1,default=lambda v:v.item()))
rates={int(r['asOf'][:4]):round(r['ten']-r['two'],5) for r in read('treasury')}
def panel():
    filings=json.loads(gzip.decompress(Path('sec/panel.json.gz').read_bytes()))
    book=defaultdict(list);pool={}
    for x in filings:
        c=x['cik'];book[c].append(x)
        y=int(x['filed'][:4])+int(x['filed'][5:]>'09-30')
        if not 2010<=y<=2023:continue
        if (y,c)not in pool or pool[y,c]['end']<x['end']:pool[y,c]=x
    obs=[]
    for (y,c),x in sorted(pool.items()):
        if x['s']<50 or abs(x['m'])>1:continue
        def nearest(h):
            match=[]
            for z in book[c]:
                if z['filed']>f'{y+max(0,h)}-09-30':continue
                gap=abs((date.fromisoformat(z['end'])-date.fromisoformat(x['end'])).days-h*365)
                if gap<=45:match.append((gap,z['filed'],z['id'],z))
            return min(match)[-1] if match else None
        a=nearest(-1);b=nearest(3)
        obs.append(dict(x,y=y,g=x['s']/a['s']-1 if a else .05,lag=a['id']if a else None,
             outcome=b['id']if b else None,known=b['filed']if b else None,
             M=b['m']if b else None,G=(b['s']/x['s'])**(1/3)-1 if b else None))
    return obs,book
def features(rows,macro):
    return np.array([[x['m']/.08,np.log(x['s'])/2,np.clip(x['g'],-.5,1)/.25]+([rates[x['y']]]if macro else [])for x in rows])
class Peers:
    def __init__(self,obs,y):
        self.y=y;self.train=train=[r for r in obs if r['y']+3<=y and r['outcome']]
        assert all(r['known']<=f'{y}-09-30' for r in train)
        self.vec=np.array([[r['G'],r['M']-r['m']] for r in train])
        self.secs=np.array([r['industry'] for r in train])
        self.ciks=np.array([int(r['cik'])for r in train])
        self.maxrep=max(Counter(self.ciks).values(),default=0)
    def draws(self,ls,macro=False):
        assert len(self.train)>=80+self.maxrep and all(x['y']==self.y for x in ls)
        X=features(self.train,macro);Q=features(ls,macro)
        global_idx=cKDTree(X).query(Q,k=80+self.maxrep)[1]
        local={}
        for s in {x['industry']for x in ls}:
            which=[i for i,x in enumerate(ls)if x['industry']==s]
            mask=np.where(self.secs==s)[0]
            if len(mask)<10:continue
            for i,arr in zip(which,cKDTree(X[mask]).query(Q[which],k=min(len(mask),40+self.maxrep))[1]):
                local[i]=mask[arr]
        out=[];counts=[];pooled=[]
        for i,x in enumerate(ls):
            c=int(x['cik']);g=global_idx[i];g=g[self.ciks[g]!=c][:80]
            l=local.get(i,np.array([],dtype=int));l=l[self.ciks[l]!=c][:40]
            counts.append(len(l));pooled.append(g)
            # Each transition enters at most once. Nearest local cases get first preference.
            a=list(dict.fromkeys([*l,*g]))[:80]
            assert len(a)==80 and c not in self.ciks[a]
            out.append(a)
        def paths(ix):
            v=self.vec[ix].copy();v[:,:,1]+=np.array([x['m']for x in ls])[:,None]
            return v
        return paths(pooled),paths(out),counts
if __name__=='__main__':
    a,b=panel()
    for y in range(2014,2025):print(y,len(Peers(a,y).train),sum(r['y']==y for r in a))
