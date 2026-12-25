from analyze import *
from paths import required,drivers,valuation,vintage,parameters,samples
from collections import defaultdict
def cross():
 a=read('forward/snapshots')['0001541617'];b=read('altimeter')
 assert a['filing']['accession']==b['provenance']['filings'][0]['accession']
 vals=defaultdict(lambda:[0,0])
 for r in b['holdings']:
    if r['putCall']or r['sshPrnamtType']!='SH':continue
    v=vals[r['cusip']];v[0]+=r['value'];v[1]+=r['sshPrnamt']
 assert [(key,v)for key,v in sorted(vals.items(),key=lambda z:(-z[1][0],z[0]))[:10]]==[(v[0],v[3:])for v in a['top']]
def run(y):
 live=y==2026;u=read('forward/pool'if live else'fresh/prices')
 facts=read('statements');annual=read('reports')
 base=[(j,r) for j,nm in enumerate(['primary','dow']) for r in read('frozen/'+nm)['rows']];hist=read('frozen/capital/annual')
 if live:hist+=read('update')
 sector={v['cik']:v['sector']for _,v in base}
 rates=read('rate26')if live else read('frozen/raw/rates')[-1]
 rate=[q['value']for q in rates['observations']if q['value']!=None][-1]/100
 def group(t):
    for k,n in [('Technology','VRSN LRCX VEEV AVGO'),('Consumer staples','KR'),('Industry & energy','LPX HEI-A POOL'),('Health','DVA'),('Networks & media','SIRI'),('Payments & data','AON')]:
        if t in n.split():return k
    return 'Consumer & retail'
 overlap={r['cik']for _,r in base if r['year']==y+1}
 excluded=[];rows=[]
 for v in u:
    t=v['ticker'];c=v['cik'];x=facts.get(f'{y}-{t}',{}).copy()
    if live:v.update(read('live/'+t))
    if t in 'BAC AXP C CB NU ALLY COF FWONK LLYVK LLYVA TSM ASML'.split():
        excluded.append([t,'financial, foreign reporter or tracker']);continue
    if live and t=='V':
        x['shares']=1867
        v['shareSource']='https://www.sec.gov/Archives/edgar/data/1403161/000140316126000134/v-20260930.htm'
    if t=='TMUS':x['debt']=8288+72522+1497
    if t=='VRSN':x.update(debt=1492.2+299.7,cash=267.3+377.6)
    if t in ('POOL','HEI-A','DHR'):x['cash']={'POOL':91.347,'HEI-A':162.103,'DHR':5682}[t]
    if not x.get('shares') or not x['prior_sales']or not x['sales'] or x['ebit']==None:
        excluded.append([t,'incomplete statement']);continue
    cap=v['spot']*x['shares'];ev=cap+(x['debt']or 0)+(x['minority']or 0)-(x['cash']or 0)
    assert ev>0 and max(x['filed'],v['date'])<=f'{y}-12-20'
    rr=v|{k:x[k]for k in ['sales','ebit','filed','shares','cash','debt','end']}|dict(cap=cap,ev=ev,debtNet=ev-cap,year=y+1,key=f'{y}-{t}',m=x['ebit']/x['sales'],growth=x['sales']/x['prior_sales']-1,sector=sector.get(c,group(t)),repeated=c in overlap)
    rows.append(rr)
    if c not in sector or live:hist+=annual[c]
    base.append((2,rr))
 hist=list({a["accn"]:a for a in hist}.values())
 panel,groups,z=vintage(y+1,hist,base)
 for r in rows:
    f,meta=parameters(r,panel,groups,rate+.055)
    dv=drivers(f,z,401+int(r['cik'])*17+(y+1)*104729)
    vals=valuation(r['m'],*dv)*r['sales']
    m,g,mt,lt,h,w,roic=f[:7]
    implied=required(m,r['ev']/r['sales'],g,mt,np.exp(lt),h,w,roic)
    r.update(implied=implied,target=mt,p=float(np.mean(vals>r['ev'])),ratio=float(np.median(vals)/r['ev']),params=f.tolist(),history=meta['annual'])
 rows=sort(rows,'p');n=len(rows)//3
 for i,r in enumerate(rows):
    r['rank']=i+1;r['bucket']='High'if i<n else 'Low'if i>=len(rows)-n else 'Middle'
 info=dict(positions=rows,excluded=excluded,cutoff=f'{y}-12-20',n=n,rate=rate)
 if not live:
    controls(rows);novel=[r for r in rows if not r['repeated']]
    info.update(result=calc(rows),control=calc(rows,'resid'),all30=ret(u),novelN=len(novel),novel=calc(novel)if len(novel)>=6 else None)
 else:
    info.update(entry='2026-12-31',exit='2027-12-31',weight=1/n,costBpsPerSide=10,benchmark=['all eligible equal weighted','SPY'],status='locked paper targets only, no orders or fills')
 save('paper'if live else 'berkshire',info)
 print(y,[(v['ticker'],round(v['p'],3))for v in rows]);print({k:v for k,v in info.items()if k!='positions'})
if __name__=='__main__':cross();run(2024);run(2026)
