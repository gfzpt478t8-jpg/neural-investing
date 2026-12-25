from score import *
from scipy.stats import binomtest
samples=['primary','dow','berkshire','fundsmith']
methods=['combined','lowDebt','business','health','marginGap','durability','score','noGap','exDebt','easier','tighter']
def net(a,c=.001):return mean(r['factor'] for r in a)*(1-c)/(1+c)-1
def summarize(v):
    if not v:return None
    n=len(v);w=sum(int(z>1.e-10)for z in v);nz=sum(int(abs(z)>1.e-10)for z in v)
    return dict(avg=mean(v),med=median(v),wins=w,n=n,p=binomtest(w,nz).pvalue if nz else 1.,ties=n-nz,
        loo=[(sum(v)-max(v))/(n-1),(sum(v)-min(v))/(n-1)]if n>1 else None)
def incidence(a):
    due=[r for r in a if r['y']<=2022];obs=[r for r in due if r['M']!=None]
    event=sum(int(r['M']-r['m']<=-.03)for r in obs);miss=len(due)-len(obs)
    return dict(n=len(a),eligible=len(due),missing=miss,known=len(obs),bad=event,
            rate=event/len(obs) if obs else None,lo=event/len(due)if due else None,hi=(event+miss)/len(due)if due else None,
            loss=sum(int(net([r])<-.20)for r in a),avg=net(a) if a else None)
def traps(years,subset):
    allRows=[];warning=[];clear=[];leverage=[];leveraged=[];records=[]
    for y,ls in years.items():
        a=[r for r in ls if r[subset]];flag=[r for r in a if r['warning']];keep=[r for r in a if not r['warning']]
        bench=order(a,'lowDebt');hold=bench[:len(keep)]
        allRows+=a;warning+=flag;clear+=keep;leverage+=hold;leveraged+=bench[len(keep):]
        if not keep or not flag:continue
        records.append(dict(year=y,n=len(a),flags=len(flag),flagged=[r['ticker']for r in flag],kept=[r['ticker']for r in keep],debt=[r['ticker']for r in hold],
                         vsAll=net(keep)-net(a),vsDebt=net(keep)-net(hold)))
    return dict(all=incidence(allRows),flagged=incidence(warning),kept=incidence(clear),debtKept=incidence(leverage),debtFlag=incidence(leveraged),
        avoid=summarize([r['vsAll']for r in records]),extra=summarize([r['vsDebt']for r in records]),years=records)
def assess(data,rerank=False):
    years={};annual=[];skipped=[]
    for y in range(2015,2026):
        a=[r.copy()for r in data if r['year']==y];n=len(a)//3
        if n<2 or any(r['factor']==None for r in a):skipped.append([y,len(a)]);continue
        if rerank:rank(a)
        years[y]=a
        row=dict(year=y,n=len(a),k=n,eligible=net(a))
        for k in methods:
            s=order(a,k);hi=s[:n];lo=s[-n:]
            row[k]=dict(high=net(hi),low=net(lo),spread=net(hi)-net(lo),picks=[r['ticker']for r in hi],excluded=[r['ticker']for r in lo])
        c=row['combined'];b=row['lowDebt']
        row.update(topDelta=c['high']-b['high'],spreadDelta=c['spread']-b['spread'],vsAll=c['high']-row['eligible'],
            expensive=net(order(a,'combined')[:n],.005)-b['high'],both50=net(order(a,'combined')[:n],.005)-net(order(a,'lowDebt')[:n],.005))
        annual.append(row)
    if not years:return dict(skipped=skipped)
    tests={k:summarize([r[k]for r in annual])for k in ['eligible','topDelta','spreadDelta','vsAll','expensive','both50']}
    for k in methods:
        tests[k]={m:summarize([r[k][m]for r in annual])for m in ('high','spread')}
        tests[k]['diff']=summarize([r[k]['high']-r['lowDebt']['high']for r in annual])
        tests[k]['cagr']=float(np.prod([1+r[k]['high']for r in annual])**(1/len(annual))-1)if len(annual)==11 else None
    return dict(n=len(data),tested=sum(map(len,years.values())),annual=annual,stats=tests,skipped=skipped,
                  cheap=traps(years,'cheap'),gap=traps(years,'optimistic'))
def run():
    data=read('scores');panels={};unique={};fresh=[]
    for k in samples:
        a=[r for r in data if r['group']==k]
        x=assess(a);panels[k]=x
        x['overlap']=sum((r['cik'],r['y'])in unique for r in a)
        for r in a:
            key=r['cik'],r['y']
            if k=='fundsmith' and key not in unique:fresh.append(r)
            unique.setdefault(key,r)
    panels['once']=assess(list(unique.values()),True)
    panels['new']=assess(fresh,True)
    coverage={k:sum(r[k]!=None for r in data)for k in qualityKeys+safetyKeys}
    out=dict(n=len(data),distinct=len(unique),issuers=len(set(c for c,y in unique)),coverage=coverage,groups=panels)
    save('results',out)
    print(out['n'],out['distinct'],out['issuers'],coverage)
    for k,x in panels.items():
        if 'stats' not in x:continue
        s=x['stats']
        print(k,x['n'],x['skipped'],[(v,round(s[v]['high']['avg']*100,2),round(s[v]['spread']['avg']*100,2))for v in ['combined','lowDebt','business','health','marginGap','noGap','exDebt']],s['topDelta'])
        for z in ('cheap','gap'):
            t=x[z];print(z,[(v,t[v]['n'],t[v]['known'],t[v]['bad'],t[v]['loss'])for v in ['flagged','kept','debtKept']],t['extra']['avg'] if t['extra']else None)
if __name__=='__main__':run()
