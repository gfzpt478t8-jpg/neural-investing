from inputs import save
from kernel import value
import tiny,original,numpy as np,ctypes,subprocess,time,platform
def run():
    x=np.ascontiguousarray(np.load('scenario.npy'));tiny.load();original.load()
    a=np.concatenate([tiny.a[k].ravel()for k in 'mu sig w0 b0 w1 b1 scale center'.split()])
    assert len(a)==111
    ref=value(*x.T);z=value(*x.T,tiny.approx)
    prev=abs(ref-value(*x.T,original.approx))
    subprocess.run('g++ -std=c++17 -O3 -march=native -fno-math-errno -fPIC -shared speed.cpp -o speed.so'.split(),check=True)
    f=ctypes.CDLL('./speed.so').batch
    ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    f.argtypes=[ctypes.c_int,ctypes.c_int,ptr,ptr,ptr];f.restype=None
    dest=np.empty(len(x));times=[[],[]]
    for i,y in enumerate([ref,z]):
        f(len(x),i,x,a,dest)
        np.testing.assert_allclose(y,dest,atol=1e-10,rtol=1e-10)
    for k in range(25):
        for i in [k%2,1-k%2]:
            t=time.perf_counter_ns();f(len(x),i,x,a,dest);dt=(time.perf_counter_ns()-t)/1e6
            if k>3:times[i].append(dt)
    med=np.median(times,axis=1)
    out=dict(device=platform.machine(),n=len(x),median=med.tolist(),ratio=med[0]/med[1],ms=times,initial95=np.quantile(prev,.95),initialMax=max(prev),initialMAE=prev.mean())
    save('speed.json',out);print('ms',med,'ratio',out['ratio'])
if __name__=='__main__':run()
