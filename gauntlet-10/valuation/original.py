import numpy as np
from pathlib import Path
from kernel import premium
from inputs import save
lo=np.array([0.,.04,.04,3.]);hi=np.array([.30,.35,.15,12.])
def features(x):
    g,r,w,d=x.T
    return np.column_stack([g,r,w,d,g*d,1/r,1/w,(r-w)/r,(r-w)/w])
def target(x):
    return premium(*x.T)
def approx(g,r,w,d):
    x=np.stack(np.broadcast_arrays(np.maximum(g,0),r,w,d),axis=-1)
    shape=x.shape[:-1];x=x.reshape(-1,4)
    h=(features(x)-a['mu'])/a['sig']
    for i in range(3):
        h=h@a[f'w{i}']+a[f'b{i}']
        if i<2:h=np.tanh(h)
    return (h[:,0]*a['scale']+a['center']).reshape(shape)
def load():
    global a
    a=dict(np.load('initial.npz'))
def train():
    from sklearn.neural_network import MLPRegressor
    rng=np.random.default_rng(42)
    x=rng.uniform(lo,hi,(80000,4))
    x[:20000,0]=rng.uniform(0,.08,20000)
    y=target(x);f=features(x)
    w=dict(mu=f.mean(0),sig=f.std(0),scale=y.std(),center=y.mean())
    model=MLPRegressor(hidden_layer_sizes=(20,12),activation='tanh',solver='adam',alpha=1e-6,max_iter=180,batch_size=512,
        learning_rate_init=.004,random_state=14,early_stopping=True,n_iter_no_change=18,tol=1e-7)
    model.fit((f-w['mu'])/w['sig'],(y-w['center'])/w['scale'])
    for i,(b,c) in enumerate(zip(model.coefs_,model.intercepts_)):
        w[f'w{i}']=b;w[f'b{i}']=c
    np.savez('initial.npz',**w)
    print(model.n_iter_,sum(u.size for u in model.coefs_+model.intercepts_))
def validate():
    load();x=np.random.default_rng(730).uniform(lo,hi,(20000,4));e=abs(approx(*x.T)-target(x))
    return dict(n=len(e),mae=e.mean(),p95=np.quantile(e,.95),maximum=e.max())
if __name__=='__main__':train();print(validate())
