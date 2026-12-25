import ctypes as ct
import numpy as np
from scipy.interpolate import RegularGridInterpolator
import neural,hybrid
from time import perf_counter as clock
AXES=[np.linspace(*a) for a in ((-.2,.5,13),(.04,.22,9),(.065,.15,9))]
GRID=np.stack(np.meshgrid(*AXES,indexing='ij'),axis=-1).reshape(-1,3)
def reference(seed=3091,n=100000):
    if not isinstance(n,int) or n<4: raise ValueError("need at least four paths")
    lib=ct.CDLL('./paths.so')
    mat=np.ctypeslib.ndpointer(np.float64,ndim=2,flags='C_CONTIGUOUS')
    lib.price.argtypes=[ct.c_int,ct.c_int,mat,mat,mat]
    lib.price.restype=None
    z=np.random.default_rng(seed).standard_normal((5,n)).cumsum(0)
    def exact(x):
        x=np.ascontiguousarray(x,dtype=float)
        if x.ndim!=2 or x.shape[1]!=3 or (x[:,1]<0).any() or not np.isfinite(x).all() or (x[:,2]<=.025).any():raise ValueError
        out=np.empty_like(x)
        lib.price(n,len(x),z,x,out)
        return out
    return exact
def outside(x):return ((x<GRID.min(0))|(x>GRID.max(0))).any(axis=1)
def train(exact):
    t=clock()
    Y=exact(GRID)
    times={'labels':clock()-t}
    t=clock()
    b=neural.fit(GRID,Y)
    times['B']=clock()-t
    t=clock()
    c=hybrid.fit(GRID,Y)
    times['C']=clock()-t
    t=clock()
    logy=np.log(Y*(GRID[:,2:3]-.025))
    d=RegularGridInterpolator(AXES,logy.reshape(13,9,9,3))
    times['D']=clock()-t
    def grid(x):
        mask=outside(x)
        out=np.empty((len(x),3))
        out[~mask]=np.exp(d(x[~mask]))/(x[~mask,2:3]-.025)
        if mask.any():out[mask]=exact(x[mask])
        return out,int(mask.sum())
    def guarded(x):
        mask=outside(x)
        out=np.empty((len(x),3))
        out[~mask]=neural.predict(b,x[~mask])
        if mask.any():out[mask]=exact(x[mask])
        return out,int(mask.sum())
    times["E"]=times["B"]
    return {'A':lambda x:(exact(x),0),'B':lambda x:(neural.predict(b,x),0),
            'C':lambda x:hybrid.predict(c,x,exact),'D':grid,'E':guarded},times
