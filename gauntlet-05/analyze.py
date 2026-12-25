import hashlib
import numpy as np,sys,json,zipfile,math,csv
from scipy.stats import rankdata,t
from statistics import mean,median
sys.path.insert(0,'frozen')
from inputs import read,save,Path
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
def ret(a):return mean(r['factor']for r in a)*999/1001-1
def stats(v):
 n=len(v);w=sum(x>0 for x in v)
 p=min(1.,2*sum(math.comb(n,i)for i in range(min(w,n-w)+1))/2**n)
 return dict(avg=mean(v),median=median(v),n=n,w=w,p=p,late=mean(v[-3:]))
def sort(a,k):
 return sorted(a,key=lambda r:(-r[k],-r['ratio']if k=='p'else 0,r['key']))
def calc(ls,k='p'):
 a=sort(ls,k);n=len(a)//3
 assert n>=2
 return dict(spread=ret(a[:n])-ret(a[-n:]),active=ret(a[:n])-ret(a),avoid=ret(a[:-n])-ret(a),bottom=ret(a[-n:]),rest=ret(a[:-n]),high=ret(a[:n]),eligible=ret(a))
def controls(b):
 def rank(k):return (rankdata([r[k]for r in b])-(len(b)+1)/2)/len(b)
 for r in b:
    r.update(value=r['ebit']/r['ev'],quality=-r['debtNet']/r['cap'],size=math.log(r['cap']))
 cols=[rank(k)for k in ['value','m','quality','size','mom']]
 X=np.column_stack([np.ones(len(b)),*cols]);target=rank('p')
 err=target-X@np.linalg.lstsq(X,target,rcond=None)[0]
 assert np.max(abs(X.T@err))<1e-8
 for i,r in enumerate(b):r.update(resid=float(err[i]),combo=float(sum(cols[j][i]for j in [0,1,2,4])/4))
def monthly_port(b,monthly):
 m=np.array([monthly[r['key']]for r in b]);wealth=np.cumprod(m,axis=1).mean(0)/1.001
 wealth[-1]*=.999
 return wealth/np.r_[1,wealth[:-1]]-1
def fit(y,f,lag=3):
 X=np.column_stack([np.ones(len(y)),f[:,[0,1,2,3,4,6]]])
 inv=np.linalg.inv(X.T@X);beta=inv@X.T@y;u=y-X@beta
 s=X*u[:,None];cov=s.T@s
 for j in range(1,lag+1):
    z=s[j:].T@s[:-j];cov+=(1-j/(lag+1))*(z+z.T)
 se=math.sqrt((inv@cov@inv)[0,0]*len(y)/(len(y)-X.shape[1]))
 return dict(alpha=12*beta[0],se=12*se,t=beta[0]/se,beta=list(beta[1:]),raw=12*np.mean(y),r2=1-u@u/np.sum((y-y.mean())**2))
def run(name):
 rows=read('frozen/'+name)['rows'];mom=read('momentum/panel');monthly=read('momentum/monthly');f=factors()
 series={k:[]for k in ['high','spread','avoid','active','bottom']};annual=[];xout=[]
 for y in range(2015,2026):
    a=[r for r in rows if r['year']==y]
    for r in a:r['mom']=mom[r['key']]['mom']
    b=[r for r in a if r['mom']!=None];controls(b)
    result=calc(a);result.update(year=y,count=len(a),observed=len(b),common=calc(b)['spread'],adjust=calc(b,'resid')['spread'],avoidAdjust=calc(b,'resid')['avoid'])
    for k in ['m','quality','value','mom','combo']:result[k]=calc(b,k)['spread']
    result['omittedMomentum']=[r['ticker']for r in a if r not in b]
    xout.extend(dict(year=y,**{k:r[k]for k in ['key','ticker','p','factor','m','quality','value','size','mom','resid','combo']})for r in b)
    ok=[r for r in a if len(monthly.get(r['key'])or[])==12 and abs(math.prod(monthly[r['key']])-r['factor'])<=.005]
    result.update(monthlyN=len(ok),omitted=[r['ticker']for r in a if r not in ok],monthlySpread=calc(ok)['spread'])
    q=sort(ok,'p');n=len(q)//3
    hi,lo,avoid,full=[monthly_port(port,monthly)for port in [q[:n],q[-n:],q[:-n],q]]
    for k,ar in dict(high=hi,bottom=lo,spread=hi-lo,avoid=avoid-full,active=hi-full).items():series[k].extend(ar)
    assert abs(np.prod(1+hi)-1-calc(ok)['high'])<.0051
    annual.append(result)
 out=dict(annual=annual,stats={k:stats([r[k]for r in annual])for k in annual[0]if k not in ['count','observed','year','monthlyN','omittedMomentum','omitted']},
   cagr={k:math.prod(1+r[k]for r in annual)**(1/11)-1 for k in ['eligible','high','bottom','rest']},
   regressions={},panel=xout)
 for k,ar in series.items():
    y=np.asarray(ar)-(f[:,5]if k in ('high','bottom')else 0)
    out['regressions'][k]=fit(y,f)|dict(t12=fit(y,f,12)['t'])
 with open(name+'-monthly.csv','w')as file:
    w=csv.writer(file);w.writerow(['date','Mkt-RF','SMB','HML','RMW','CMA','RF','Mom',*series])
    for i,fr in enumerate(f):w.writerow([f'{2015+i//12}-{i%12+1:02}',*fr,*[s[i]for s in series.values()]])
 save(name,out)
 print(name,len(xout),sum(a['monthlyN']for a in annual))
 print({k:(round(v['avg']*100,2),v['w'])for k,v in out['stats'].items()})
 print(out['cagr'],[(k,round(v['alpha']*100,2),round(v['t'],2))for k,v in out['regressions'].items()])
if __name__=='__main__':
 for n in ('primary','dow'):run(n)
