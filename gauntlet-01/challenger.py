"""Exploratory post-protocol control using fewer quasi-random draws, without training."""
from bench import *
from scipy.stats import qmc
from scipy.special import ndtri
import ctypes as ct
def challenge():
    panel,_=cohort()
    sales=np.array([[r[3] for r in a] for a in panel.values()],float)
    vals=json.load(open('values.json'))
    assert list(panel)==vals['tickers']
    setup=clock()
    z=ndtri(qmc.Sobol(5,scramble=True,seed=434).random_base2(12)).T.cumsum(0).copy()
    lib=ct.CDLL('./paths.so')
    mat=np.ctypeslib.ndpointer(np.float64,ndim=2,flags='C_CONTIGUOUS')
    lib.price.argtypes=[ct.c_int,ct.c_int,mat,mat,mat]
    lib.price.restype=None
    prep=clock()-setup
    def run(a):
        x=features(sales,*a)
        y=np.empty_like(x)
        lib.price(z.shape[1],len(x),z,x,y)
        return y*sales[:,-1:]
    out={};ref=reference()
    a=vals['scenarios']['base']
    def full():return ref(features(sales,*a))*sales[:,-1:]
    full();run(a)
    raw={'full':[],'sobol':[]}
    for i in range(11):
        for name in list(raw)[::1 if i%2 else -1]:
            t=clock()
            y=full() if name=='full' else run(a)
            raw[name].append((clock()-t)*1000)
    for k,arg in vals['scenarios'].items():
        y=run(arg);a0=np.array(vals['usd'][k]['A'])
        out[k]=stats(y,a0)
        if k=='base':base_y,base_a=y,a0
        else:
            d=y[:,1]/base_y[:,1]-1
            da=a0[:,1]/base_a[:,1]-1
            out[k].update(p95_shock_pp=np.percentile(abs(d-da)*100,95),wrong_direction=int((d*da<=0).sum()))
    result=dict(prep_s=prep,trials_ms=raw,median_ms=np.median(raw['sobol']),p95_ms=np.percentile(raw['sobol'],95),
            speedup=median(raw['full'])/median(raw['sobol']),errors=out)
    write('challenger',result)
if __name__=='__main__': challenge()
