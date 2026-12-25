"""Exploratory rolling calibration. All scoring uses mature errors only."""
from calibrate import *
def repair(archive,y,ls):
    pooled=[];by=defaultdict(list)
    for r in archive:
        if r['y']+3>y or r['M']==None:continue
        assert r['known']<=f'{y}-09-30'
        lo,mid,hi=r['sic']['m'];t=r['M']
        ratio=abs(t-mid)/max(.001,hi-mid if t>mid else mid-lo)
        pooled.append(ratio);by[r['industry']].append(ratio)
    def q(v):return float(np.quantile(v,.8,method='higher'))
    base=q(pooled);scales={}
    for s,a in by.items():
        w=len(a)/(len(a)+100)
        scales[s]=w*q(a)+(1-w)*base if len(a)>=30 else base
    for v in ls:
        lo,m,hi=v['sic']['m']
        def scaled(f):return {'m':[m-f*(m-lo),m,m+f*(hi-m)]}
        v['old']=scaled(scales.get(v['industry'],base))
        v['curve']=scaled(base)
    return dict(n=len(pooled),factor=base,scales=scales)
def main():
    data,_=panel();allrows=[];years={};evaluation=[]
    for y in range(2014,2024):
        model=Peers(data,y);ls=[x for x in data if x['y']==y]
        p,s,n=model.draws(ls)
        for k,a in [('sic',s),('pool',p)]:
            q=np.quantile(a[:,:,1],[.1,.5,.9],axis=1).T
            for i,x in enumerate(ls):x[k]={'m':q[i].tolist()}
        if y>=2018:
            factor=repair(allrows,y,ls);evaluation+=ls
            years[y]=dict(fit=factor,result=quantify(ls,'m'))
        allrows+=ls
    def clean(x):
        if type(x)==dict:
            return {dict(curve='globalBand',old='industryBand').get(k,k):clean(v)for k,v in x.items()}
        return x
    groups={k:quantify([v for v in evaluation if v['industry']==int(k)],'m')for k in read('calibration')['groups']}
    out=clean(dict(years=years,groups=groups,all=quantify(evaluation,'m'),selection={key:dict(n=len(a),observed=sum(r['M']!=None for r in a))for key,a in [('loss',[r for r in evaluation if r['m']<0]),('rest',[r for r in evaluation if r['m']>=0])]}))
    print(out['all']);save('repair',out)
if __name__=='__main__':main()
