"""Price-independent three-year forecast replication on original annual filings."""
import sys, csv, json, statistics as st
from collections import defaultdict,Counter
sys.path.insert(0,'frozen')
from paths import *
def dataset(y):
    raw=read('broad/'+str(y))['rows'];d={}
    for x in sorted(raw,key=lambda v:v['filed']):
        sic=int(x['sic']or 0);c=x['cik']
        if not sic or 6000<=sic<7000 or c in d:continue
        s=next((x[k]for k in ['Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax']if k in x),None)
        if not s or s<=0 or 'OperatingIncomeLoss'not in x:continue
        d[c]=dict(s=s,m=x['OperatingIncomeLoss']/s,cik=c,industry=sic//100,name=x['name'],id=x['adsh'])
    return d
def score(v):
    mask=[r for r in v if r['actualM']!=None];n=len(mask)
    if not n:return dict(n=0)
    out=dict(n=len(v),matched=n,unique=len({r['cik']for r in v}))
    for k in ['sales','margin','sector','pooled']:
        stat=[]
        for r in mask:
            t=r['actualG' if k=='sales'else 'actualM'];a,b=r[k]
            stat.append([a<=t<=b,b-a,b-a+10*max(0.,a-t,t-b)])
        h,w,s=np.mean(stat,axis=0).tolist()
        out[k]=dict(hit=h,width=w,score=s,lower=h*n/len(v),upper=1-(1-h)*n/len(v))
    return out
def run():
    data={y:dataset(y) for y in range(2015,2027)}
    output=[]
    for y in range(2018,2024):
        pairs=[]
        for i in range(2015,y-2):
            for c,x in data[i].items():
                b=data[i+3].get(c)
                if b:pairs.append([clip((b['s']/x['s'])**(1/3)-1,-.35,.65),clip(b['m']-x['m'],-.3,.3)])
        pairs=np.array(pairs)
        # Standardized shocks depend only on historical observations at March 31.
        norm=(pairs-pairs.mean(0))/np.maximum(pairs.std(0),.005)
        peers=defaultdict(list);errors=defaultdict(list)
        for x in data[y].values():peers[x['industry']].append(x['m'])
        for r in output:
            if r['s']>=50 and r['year']+3<=y and r['actualM']!=None:
                t=r['actualM'];mid=r['mid'];err=abs(t-mid)/max(.001,r['margin'][1]-mid if t>mid else mid-r['margin'][0])
                errors[r['industry']].append(err);errors[0].append(err)
        scales={k:float(np.quantile(v,.8,method='higher'))for k,v in errors.items()if len(v)>=30}
        for c,x in data[y].items():
            if c not in data[y-1]:continue
            u=[data[i].get(c)for i in range(max(y-4,2015),y+1)]
            m=x['m'];margins=[a['m']for a in u if a];growth=[clip(b['s']/a['s']-1,-.35,.65)for a,b in zip(u,u[1:])if a and b]
            peer=peers[x['industry']];pm=median(peer)if len(peer)>=5 else .14
            g=clip(.4*clip(growth[-1],-.3,.6)+.4*median(growth)+.01,-.13,.40)
            mt=clip(.55*clip(m,-.30,.75)+.35*clip(median(margins),-.20,.7)+.1*clip(pm,0,.50),-.10,.65)
            gs=clip(.043+.43*(np.std(growth) if len(growth)>1 else .13)+.12*abs(g-.05),.05,.20)
            ms=clip(.023+.61*np.std(margins)+.075*abs(m-mt),.025,.18)
            rng=np.random.default_rng(401+int(c)*17+y*104729)
            z=norm[rng.integers(len(norm),size=4096)];a,b=rng.standard_normal((2,4096))
            G=quant(np.clip(g+gs*(.8*z[:,0]+.6*a),-.45,.85))
            l,mid,h=quant(np.clip(mt+ms*(.8*z[:,1]+.6*(.25*a+np.sqrt(.9375)*b)),-.4,.8))
            def widen(t):return [mid+t*(l-mid),mid+t*(h-mid)]
            pooled=scales.get(0,1.);sec=scales.get(x['industry'],pooled)
            actual=data[y+3].get(c)
            output.append(dict(**x,year=y,sales=[G[0],G[2]],margin=[l,h],mid=mid,sector=widen(sec),pooled=widen(pooled),local=x['industry']in scales,
                actualM=actual['m'] if actual else None,actualG=(actual['s']/x['s'])**(1/3)-1 if actual else None))
    wide=score(output);save('allforecasts',output);output=[v for v in output if v['s']>=50]
    result=dict(inclusive=wide,full=score(output),late=score([r for r in output if r['year']>=2021]),annual={y:score([r for r in output if r['year']==y])for y in range(2018,2024)},
         examples=[(r['name'],r['year'],r['actualM'])for r in output if r['cik']in ('887921','1813756','1592058')],local=sum(r['local']for r in output))
    save('breadth',result);save('forecasts',output)
    print(result['full'],result['late'],result['examples'])
if __name__=='__main__':run()
