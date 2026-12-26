from inputs import get
from kernel import value
import numpy as np
from scipy.stats import rankdata
def direct(x):
    m,g,M,k,r,w,d,age=x.T
    s=(1+g)**age;v=np.zeros(len(x));df=np.ones(len(x))
    for j in range(1,4):
        v-=df*np.maximum(s*g,0)*k
        df/=1+w;s*=1+g
        op=s*(m+(M-m)*j/3)
        v+=df*(op-.23*op.clip(0))
    profit=.77*op.clip(0)
    for i in range(12):
        fade=(1-i/d).clip(0)
        h=.025+(g.clip(0)-.025)*fade
        v-=df*profit*h/(w+(r-w)*fade)
        profit*=1+h
        df/=1+w
        v+=df*profit
    return v+df*profit/w
def main():
    d=get('results.json');data=get('evaluated.json.gz');x=np.load('scenario.npy')
    assert x.shape==(133120,8)
    np.testing.assert_allclose(value(*x.T),direct(x),rtol=1e-10,atol=1e-10)
    assert len({(r['y'],r['cik'])for r in data})==1664
    q=get('simulation.json');assert all(v['known']<=y+'-09-30'for y,v in q['history'].items())
    assert len(set(r['cik']for r in data))==282
    for group,weight in [('main','weight10'),('hedge','hedgeWeight'),('combined','combinedWeight')]:
        for y in d[group]['annual']:
            a=[r for r in data if r['y']==y['year']-1 and (not r['virgin'] or group!='main')]
            w=np.array([r[weight]for r in a])
            assert abs(sum(w))<1e-9 and abs(abs(w).sum()-2)<1e-9
            for k in ('cap','g','m','mom','low','value'):
                assert abs(w@rankdata([r[k]for r in a]))<1e-8
            for i in set(r['industry']for r in a):
                assert abs(sum(r[weight]for r in a if r['industry']==i))<1e-9
            assert abs(w@np.prod([r['monthly']for r in a],axis=1)*999/1001-y['model'])<1e-9
    assert abs(d['main']['stats']['gap']['avg']-.00613238844348)<1e-9
    print('Checked 133120 explicit cash flows, 1664 security-years, G09 replication and neutral weights.')
if __name__=='__main__':main()
