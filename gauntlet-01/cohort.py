from datetime import date
import numpy as np, json
from pathlib import Path
def days(a,b):return (date.fromisoformat(a)-date.fromisoformat(b)).days
def valid(r):
    return r[4]=='USD' and r[3]>0 and 350<=days(r[1],r[0])<=380 and sum(v*w for c,v,w in r[6])==r[3]
def cohort(cut='2025-06-30'):
    names={};reject={};ids=set()
    for s in Path('universe.txt').read_text().split():
        p=Path('data',s+'-revenue.json')
        if not p.exists():reject[s]='unavailable';continue
        d=json.loads(p.read_text())
        rows=[r for r in d['rows'] if r[2]<=cut and r[1]<=cut]
        a=rows[-3:]
        if len(a)<3 or not all(map(valid,a)) or days(cut,a[-1][1])>550 or any(days(i[0],j[1])!=1 for i,j in zip(a[1:],a)):
            reject[s]='history or period filter';continue
        if d['cik'] in ids:reject[s]='duplicate';continue
        if len(names)>=100:reject[s]='reserve';continue
        ids.add(d['cik']); names[s]=a
    return names,reject
def features(sales,shift=0.,rate=.10):
    dg=np.diff(np.log(sales),axis=1)
    g=dg.mean(1)+shift
    sig=np.clip(np.abs(dg[:,1]-dg[:,0])/np.sqrt(2.),.04,.22)
    return np.column_stack([g,sig,np.full(len(g),rate)])
if __name__=='__main__':
    a,b=cohort();print(len(a),b)
