from gather import *
from math import isclose,prod
from statistics import mean
import csv
cov=load('coverage')
assert len(cov['overlaps'])==19 and all(i and j for _,i,j in cov['overlaps'])
assert sum(sum(z.values())for z in cov['counts'].values())==220
src=load('index/sources')
names=set(src['initial_members'])
for y,ls in load('index/composition').items():
    for q in src['change_log']:
        if q['date'][:4]==y:
            assert set(q['remove'])<=names
            names.difference_update(q['remove']);names.update(q['add'])
    assert sorted(names)==sorted(ls) and len(ls)==30
def audit(s):
    d=load(s);a=d['rows'];f=load(('' if s=='primary' else 'index/')+'fund/panel')
    n=20 if s=='primary'else 30
    assert len(set(r['key']for r in a))==11*n
    checks=0;maxerr=0
    for r in a:
        x=f[r['key']]
        for k in ['sales','prior_sales','ebit','shares','cash','debt','minority']:
            parts=x['provenance'].get(k,[])
            if not parts:continue
            checks+=len(parts)
            assert all(q['filed']<=r['key'][:4]+'-12-20'for q in parts)
            v=sum(q['value']for q in parts)
            if k in ['sales','prior_sales','ebit']and len(parts)==3:v-=2*parts[-1]['value']
            assert isclose(v,r[k],abs_tol=1e-6),(r['key'],v,k,r[k])
        if r.get('root')!='exact':continue
        g=r['implied'];sales=r['sales'];ev=0
        for i,rate in enumerate([g]*3+[(g+.025)*.5,.025],1):
            delta=sales*rate;sales+=delta
            op=sales*((5-i)*r['m']+i*r['target'])/5
            ev+=((.77 if op>0 else 1)*op-max(delta,0)*.5)/1.1**i
        ev+=sales*1.025*.77*r['target']*(1-.025/.12)/.075/1.1**5
        maxerr=max(maxerr,abs(ev-r['ev'])/r['cap'])
    assert maxerr<1e-4
    for z in d['annual']:
        b=[r for r in a if r['year']==z['year']]
        assert len(b)==n and all(r['factor']>=0 for r in b)
        p=sorted([r for r in b if 'gap'in r],key=lambda r:(r['implied']-r['base'],r['key']))
        k=len(p)//3
        assert k==z['size']
        for field,arr in [('all',b),('eligible',p),('high',p[:k]),('low',p[-k:])]:
            assert abs(sum(r['factor']*999/1001-1 for r in arr)/len(arr)-z[field])<1e-10
    return dict(observations=len(a),facts=checks,exact=d['roots']['exact'],maxResidual=maxerr,years=11)
out={s:audit(s)for s in ('primary','dow')}
save('audit',out);print(out)
with open('positions.csv','w') as f:
    fields='universe year key ticker name votes bucket rank spot date end filed sales prior_sales ebit cash debt minority shares shares_basis cap ev m target needMargin growth base implied root gap real m3 surprise factor reason notes marketNote'.split()
    w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader()
    for s in out:
        for r in load(s)['rows']:w.writerow(dict(r,universe=s))
