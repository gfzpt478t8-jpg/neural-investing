import hashlib
import numpy as np,sys,json,zipfile,math,csv
from scipy.stats import rankdata,t
from statistics import mean,median
from pathlib import Path
def factors():
 out={}
 for file in sorted(Path('factors').glob('*.zip'),key=lambda p:'Momentum'in p.name):
    z=zipfile.ZipFile(file)
    for line in z.read(z.namelist()[0]).decode('latin1').splitlines():
        a=line.strip().split(',')
        if len(a[0])==6 and a[0].isdigit()and '201501'<=a[0]<='202512':
            out.setdefault(a[0],[]).extend(float(s)/100 for s in a[1:])

 assert len(out)==132 and all(len(v)==7 and min(v)>-.99 for v in out.values())
 a=np.array([out[k] for k in sorted(out)])
 if hashlib.sha256(a.astype('<f8').tobytes()).hexdigest()!='6648434ac93a2cbdfa3c322b39959c5034e4492e3f2c0504640a6ba756729fef':
    print('Warning: monthly factor history has been revised since this study.')
 return a
def fit(y,f,lag=3):
 X=np.column_stack([np.ones(len(y)),f[:,[0,1,2,3,4,6]]])
 inv=np.linalg.inv(X.T@X);beta=inv@X.T@y;u=y-X@beta
 s=X*u[:,None];cov=s.T@s
 for j in range(1,lag+1):
    z=s[j:].T@s[:-j];cov+=(1-j/(lag+1))*(z+z.T)
 se=math.sqrt((inv@cov@inv)[0,0]*len(y)/(len(y)-X.shape[1]))
 return dict(alpha=12*beta[0],se=12*se,t=beta[0]/se,beta=list(beta[1:]),raw=12*np.mean(y),r2=1-u@u/np.sum((y-y.mean())**2))
