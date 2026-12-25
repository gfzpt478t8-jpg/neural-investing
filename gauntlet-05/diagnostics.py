from analyze import *
def assess(name):
    rows=read('frozen/'+name)['rows'];monthly=read('momentum/monthly');f=factors()
    out={};miss=0
    for b in ['removed','retained']:
        vals=[r['factor']*999/1001-1 for r in rows if (r['bucket']=='Low')==(b=='removed')]
        out[b]=dict(n=len(vals),negative=sum(q<0 for q in vals),bad=sum(q<-.2 for q in vals))
    out['caught']=sum(min([r for r in rows if r['year']==y],key=lambda q:q['factor'])['bucket']=='Low'for y in range(2015,2026))
    out['stress']={}
    for mode in ('smooth','first','last','market'):
        d=dict(monthly)
        for r in rows:
            if d.get(r['key']):continue
            v=r['factor']
            m=np.ones(12)
            if mode=='smooth':m[:]=v**(1/12)
            if mode=='first':m[0]=v
            if mode=='last':m[-1]=v
            if mode=='market':
                i=12*(r['year']-2015);m=1+f[i:i+12,0]+f[i:i+12,5];m*= (v/np.prod(m))**(1/12)
            d[r['key']]=m.tolist()
        y=[]
        for yr in range(2015,2026):
            a=sort([r for r in rows if r['year']==yr],'p');n=len(a)//3
            y.extend(monthly_port(a[:n],d)-monthly_port(a[-n:],d))
        out['stress'][mode]=fit(np.array(y),f)
    out['sensitivity']=[]
    for year in range(2015,2026):
        raw=read(name)
        with open(name+'-monthly.csv')as fil:rows2=list(csv.DictReader(fil))
        ar=np.array([float(r['spread'])for r in rows2]);take=np.array([not r['date'].startswith(str(year)) for r in rows2])
        out['sensitivity'].append([year,fit(ar[take],f[take])['alpha']])
    return out
if __name__=='__main__':
    out={k:assess(k)for k in ('primary','dow')};save('diagnostics',out)
    for k,v in out.items():print(k,v['removed'],v['retained'],v['caught'],[(s,round(q['alpha'],4),round(q['t'],3))for s,q in v['stress'].items()])
