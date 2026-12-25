from score import *
from peers import panel,Peers,gzip
def load():
    # Confirm individual amounts in the archived balance sheets or the footnote.
    patch={'2016-PYPL':dict(debt=0.),'2017-PYPL':dict(debt=800.),'2014-V':dict(debt=0.),'2015-V':dict(debt=0.),'2018-META':dict(debt=0.),
       '2017-MMM':dict(cash=2831+586),'2018-MMM':dict(cash=3185+338),
       '2023-PG':dict(cash=9733),'2024-PG':dict(cash=12156)}
    for y,cash,current in [(2018,1443+550,183),(2019,2259,520),(2020,4267,473),(2021,3995,281),(2022,2938,266)]:
        patch[f'{y}-EL']=dict(cash=cash,current=current)
    for y,credit,lt in [(2016,488,599.137),(2017,686.25,604.149),(2018,414.5,602.416),(2019,229.5,696.634),(2022,633,760.814)]:
        patch[f'{y}-IDXX']=dict(debt=credit+lt)
    assert '800 million' in str(read('marks/pypl-notes'))
    raw=read('ttm');items=[];exc=[]
    for r in read('new/positions'):
        y,t=r['year']-1,r['ticker'];k=f'{y}-{t}';x=raw[k].copy()
        if k in patch:
            assert read('marks/'+k)['accn']==x['provenance']['sales'][-1]['accn']
            x.update(patch[k]);x['debt']+=x.get('current',0)
        if r.get('cashOnly'):exc.append([k,'cash before entry']);continue
        if not (x['sales'] and x['prior_sales'] and x['shares']) or x['ebit']==None or x['debt']==None or x['cash']==None:
            exc.append([k,'incomplete statement']);continue
        assert x['cik']==r['cik']and max(x['filed'],r['date'])<=str(y)+'-12-20'
        cap=x['shares']*r['spot'];net=x['debt']-x['cash']+(x['minority']or 0);ev=cap+net
        if ev<=0:exc.append([k,'EV']);continue
        f=x.get('future3_sales');e=x.get('future3_ebit')
        ok=y<=2022 and f and f>0 and e!=None
        items.append(dict(key=k,year=y+1,y=y,group='fundsmith',ticker=t,cik=x['cik'],s=x['sales'],m=x['ebit']/x['sales'],g=x['sales']/x['prior_sales']-1,net=net,ev=ev,cap=cap,
            spot=r['spot'],date=r['date'],filed=x['filed'],factor=r['factor'],M=e/f if ok else None,G=(f/x['sales'])**(1/3)-1 if ok else None,
            quality=-net/cap,value=x['ebit']/ev))
    return items,exc,patch
def main():
    a,exc,patch=load()
    obs,book=panel()
    for x in json.loads(gzip.decompress(Path('sec/allcodes.json.gz').read_bytes()))+read('classification'):
        book[x['cik']].append(x)
    for r in a:
        latest=max((x for x in book[r['cik']]if x['filed']<=str(r['y'])+'-12-20'),key=lambda v:v['filed'],default={})
        r['industry']=latest.get('industry',-1);r['sicSource']=latest.get('id')
    for y in range(2014,2025):
        ls=[r for r in a if r['y']==y]
        p=Peers(obs,y);_,cases,loc=p.draws(ls)
        rate=read('treasury')[y-2010]
        for i,r in enumerate(ls):
            g,m=cases[i].T;w=rate['decTen']/100+.055;r.update(gHat=float(np.clip(median(g),-.45,.85)),local=loc[i],w=w)
            v=valuation(r['m'],np.clip(g,-.45,.85),np.clip(m,-.4,.8),1.5,3,w,.1)*r['s']/r['ev']
            r.update(need=solve(r,0),score=float(np.mean(v>1)),scoreTie=median(v))
    matches={(r['y'],r['cik']):r for r in read('frozen/securities')}
    conflicts=[]
    for r in a:
        other=matches.get((r['y'],r['cik']))
        if other:
            diff={k:[r[k],other[k]]for k in ('factor','cap','net','ev','m','g','score','need')if abs(r[k]-other[k])>1.e-5}
            if diff:conflicts.append([r['key'],diff])
    print(len(a),len(exc),sum(1 for r in a if r['industry']==-1),'unknown SIC',len(conflicts),'differences')
    save('additional',a);save('mapping',dict(excluded=exc,patch=patch,conflicts=conflicts))
if __name__=='__main__':main()
