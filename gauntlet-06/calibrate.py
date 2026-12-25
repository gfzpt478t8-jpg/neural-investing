from peers import *
from statistics import median,mean
def quantify(a,metric):
    k='M'if metric=='m'else 'G'
    seen=[v for v in a if v[k]!=None]
    n=len(seen)
    def score(method):
        vals=[]
        for r in seen:
            t=r[k];lo,mid,hi=r[method][metric]
            vals.append([abs(t-mid),lo<=t<=hi,hi-lo,hi-lo+10*max(0,t-hi,lo-t),t-mid])
        V=np.asarray(vals);hits=int(sum(V[:,1]))
        return dict(error=median(V[:,0]),hit=hits/n,width=median(V[:,2]),loss=median(V[:,3]),bias=median(V[:,4]),
                    lo=hits/len(a),hi=(hits+len(a)-n)/len(a),lowerMiss=sum(int(r[method][metric][0]>r[k]) for r in seen))
    methods=['pool','sic','curve']+(['old'] if 'old'in a[0]else [])
    return dict(n=len(a),observed=n,issuers=len(set(r['cik']for r in a)),
       simple=median(abs(r[k]-(r['m']if metric=='m'else .05))for r in seen),
       **{h:score(h)for h in methods})
def run():
    data,_=panel();rows=[];years={};prior={r['id']:r for r in read('baseline/forecasts')}
    for y in range(2018,2024):
        model=Peers(data,y);ls=[x for x in data if x['y']==y]
        p,s,n=model.draws(ls);_,cl,_=model.draws(ls,True)
        fs=[np.quantile(v,[.1,.5,.9],axis=1).transpose(1,2,0) for v in (p,s,cl)]
        yr=[]
        for i,x in enumerate(ls):
            o=x|dict(local=n[i])
            for label,f in zip(['pool','sic','curve'],fs):o[label]={'g':f[i,0].tolist(),'m':f[i,1].tolist()}
            yr.append(o)
        rows+=yr;years[y]=quantify(yr,'m')|dict(train=len(model.train),curveSlope=rates[y])
    same=[]
    for r in rows:
        a=prior.get(r['id'])
        if a and a['actualM']!=None and r['M']!=None and abs(a['actualM']-r['M'])<1e-8:
            same.append(r|dict(old={'m':[a['margin'][0],a['mid'],a['margin'][1]]}))
    groups={}
    for s,k in Counter(r['industry']for r in rows).most_common():
        if k>=100:groups[s]=quantify([r for r in rows if r['industry']==s],'m')
    sec=read('sec/coverage')
    out=dict(annual=years,margin=quantify(rows,'m'),growth=quantify(rows,'g'),common=quantify(same,'m'),
        groups=groups,nonDec=sum(r['end'][5:]!='12-31' for r in rows),local=sum(r['local']==40 for r in rows),
        lagMissing=sum(r['lag']==None for r in rows),records=sec['accepted'],companies=sec['issuers'],quarters=len(sec['quarters']))
    Path('forecasts.json.gz').write_bytes(gzip.compress(json.dumps(rows,allow_nan=False).encode(),mtime=0))
    save('calibration',out)
    print(out['margin']);print('common',len(same));print('groups',len(groups))
if __name__=='__main__':run()
