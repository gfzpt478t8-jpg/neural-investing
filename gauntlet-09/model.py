from inputs import get,save
from peers import panel,Peers
from collections import Counter
import numpy as np
from datetime import date
def days(a,b):return (date.fromisoformat(a)-date.fromisoformat(b)).days
def nearest(ls,end,yr,cut):
 a=[(abs(days(r['end'],end)-365*yr),r['filed'],r['id'],r) for r in ls if r['filed']<=cut and abs(days(r['end'],end)-365*yr)<=45]
 return min(a)[-1] if a else None
def dcf(m,g,M,w,b=2/3):
 s=1.;ev=0.
 for i in range(1,11):
  rate=g if i<=3 else .025+(g-.025)*2**(-(i-3)/3)
  delta=s*rate;s=s+delta
  op=s*(m+(M-m)*i/3 if i<3 else M)
  ev+=(op-.23*np.maximum(0,op)-np.maximum(delta,0)*b)/(1+w)**i
 return ev+s*1.025*np.maximum(0,M)*.77*.75/(w-.025)/(1+w)**10
def solve(fn,p,lo,hi):
 for _ in range(55):
  mid=(lo+hi)*.5
  lo,hi=np.where(fn(mid)<p,mid,lo),np.where(fn(mid)<p,hi,mid)
 return (lo+hi)*.5
def forecast(rows,train,y,w):
 nn=Peers(train,y);_,paths,n=nn.draws(rows)
 G,M=np.median(paths,axis=1).T
 m=np.array([r['m']for r in rows]);v=np.array([r['ev']/r['s']for r in rows])
 def margin(delta):
  fn=lambda t:dcf(m,G,t,w+delta)
  z=solve(fn,v,-5.,100.)
  assert np.max(abs(fn(z)/v-1))<1e-8
  return z
 h=margin(0);easy=margin(-.015);hard=margin(.015)
 fun=lambda t:dcf(m,t,M,w)
 grid=np.linspace(-.30,.60,181)[:,None];val=fun(grid)
 ok=(val[0]<=v)&(val[-1]>=v)&(np.diff(val,axis=0)>0).all(axis=0)
 growth=solve(fun,v,-.30,.60)
 free=dcf(m,G,M,w,0);cost=free-dcf(m,G,M,w,1)
 b=(free-v)/np.where(cost>1e-8,cost,1.)
 for i,r in enumerate(rows):
  r.update(w=w,G=G[i],M=M[i],need=h[i],gap=M[i]-h[i],naive=m[i]-h[i],easy=M[i]-easy[i],hard=M[i]-hard[i],needG=growth[i]if ok[i]else None,
   needB=b[i] if cost[i]>1e-8 and G[i]>.01 else None,local=n[i])
 return dict(n=len(nn.train),ciks=len(set(nn.ciks)),last=max(x['known']for x in nn.train))
def run(extra=False):
 raw,book=panel();bl=get('identity/blocked.json');blocked=set(bl['all']);prior=set(bl['prior']);scored=set(bl['scored'])
 train=[r for r in raw if r['cik']not in blocked]
 assert not {x['cik']for x in train}&blocked
 universe=get('fresh/rows.json' if extra else 'universe.json.gz');api=get('feeds.json');cusip=get('cusips.json')
 samples=[];ledger=[];training={};seen=set()
 for y in range(2014,2025):
  cut=f'{y}-12-20';cohort=[];feed=api[str(y)];held={cusip[k]for k in feed['held']}
  for q in universe:
   if q['y']!=y:continue
   c=q['cik'];assert c in blocked and q['date']<=cut
   log=dict(y=y,cik=c,ticker=q['ticker']);ledger.append(log)
   if c in prior:log['reason']='prior';continue
   if q['mom']==None or q['cap']+q['net']<=0:log['reason']='price or momentum';continue
   ls=book[c];r=max((x for x in ls if x['filed']<=cut),key=lambda x:x['end'],default=None)
   if not r or days(cut,r['end'])>450 or r['s']<50 or abs(r['m'])>1:log['reason']='annual';continue
   lag=nearest(ls,r['end'],-1,cut)
   if not lag:log['reason']='lag';continue
   log['reason']='tested';ev=q['cap']+q['net']
   flag=(q['ticker'] in held or q['label'] in held) if feed['matched'] else None
   row=q|dict(industry=int(q['industry']),annual=r['id'],lag=lag['id'],filed=r['filed'],end=r['end'],s=r['s'],m=r['m'],g=r['s']/lag['s']-1,ev=ev,low=-q['net']/q['cap'],value=r['s']*r['m']/ev,
    virgin=c not in scored,first=c not in seen,held=flag)
   cohort.append(row);seen.add(c)
  training[y]=forecast(cohort,train,y,.055+feed['rate'])
  print(y,len(cohort),sum(r['first']for r in cohort),sum(r['virgin']for r in cohort),sum(bool(r['held'])for r in cohort),training[y])
  samples.extend(cohort)
 assert any(r['local'] for r in samples) and all(r['virgin']==extra for r in samples)
 save('extra.json.gz' if extra else 'forecasts.json.gz',samples);save('extra_selection.json' if extra else 'selection.json',dict(coverage=Counter(r['reason'] for r in ledger),training=training,rows=ledger))
if __name__=='__main__':run();run(True)
