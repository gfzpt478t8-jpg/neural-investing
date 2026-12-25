from study import *
from model import solve,enterprise

def diagnostic(name):
    study=load(name)
    rows=study['rows']
    eligible=[r for r in rows if 'gap'in r]
    for r in eligible:
        m=r['m'];ev=r['ev']/r['sales'];g=r['base']
        # Positive EBIT at both endpoints gives a linear value in the terminal margin.
        a,b=0.,1.
        if enterprise(g,m,a,.1)<=ev<=enterprise(g,m,b,.1):
            for _ in range(48):
                c=(a+b)/2
                if enterprise(g,m,c,.1)>ev:b=c
                else:a=c
            r['needMargin']=(a+b)/2
        if m>0:
            flat,flag=solve(ev,m,m,.10)
            r['constant']=flat;r['constantFlag']=flag
            if flat is not None:r['flatScore']=g-flat
        if r['future3_ebit'] is not None and r['future3_sales']:
            r['m3']=r['future3_ebit']/r['future3_sales']
    def variant(func=lambda r:True,k='gap'):
        out={}
        for y in range(2015,2026):
            p=portfolio([r for r in eligible if r['year']==y and func(r)],k)
            if p:out[y]=p['spread']
        return dict(years=out,mean=mean(out.values()),reserve=mean(v for k,v in out.items()if k>=2023))
    def issuer(t):return 'Alphabet' if t in ['GOOG','GOOGL']else t
    drop={t:variant(lambda r:issuer(r['ticker'])!=t)for t in sorted(set(issuer(r['ticker'])for r in eligible))}
    extras={'clean':variant(lambda r:not r['mixed'] and r['ticker']!='CAT' and 'Noncurrent debt only' not in r['notes']),'flatRef':variant(lambda r:r.get('flatScore')!=None),'flatN':sum('flatScore'in r for r in eligible),'flat':variant(k='flatScore'),'bridge':variant(lambda r:r['debt']is not None and r['cash']is not None),
          'shares':variant(lambda r:r['shares_basis']!='WeightedAverageNumberOfSharesOutstandingBasic'),
          'exIssuer':drop}
    absolute=[r for r in eligible if r['gap']>0]
    mature=[r for r in absolute if 'surprise'in r and r['root']=='exact']
    extras.update(positive=len(absolute),matched=len(mature),wins=sum(r['surprise']>0 for r in mature),
      exactBeat=sum(r.get('surprise',-5)>0 for r in eligible if r['root']=='exact'),ceiling=sum(r['root']=='above'for r in eligible),
      incomplete=sum(r['cash']==None or r['debt']==None for r in eligible),proxy=sum(r['shares_basis']=='WeightedAverageNumberOfSharesOutstandingBasic'for r in eligible))
    stats=study['stats']
    rules={'8+ positive years':stats['spread']['pos']>=8,'All three reserve years positive':stats['reserve']['pos']==3,'Two-sided sign p < 0.05':stats['spread']['p']<.05,
     'Positive at 50 bp per side':stats['cost']['mean']>0,'Positive at both 8% and 12% WACC':min(stats['w8']['mean'],stats['w12']['mean'])>0,'Beats sales yield spread':stats['spread']['mean']>stats['sales']['mean']}
    study.update(rules=rules,extra=extras)
    for k in ('mean','reserve'):
        print(k,[(f(drop,key=lambda t:drop[t][k]),round(f(d[k]for d in drop.values()),4))for f in (min,max)])
    if name=='primary':
        extras['altabaNAVimpact']=23.21/57.94/20*.999/1.001
    print({k:v if not isinstance(v,dict)else v.get('mean')for k,v in extras.items()})
    print([(r['ticker'],r['year'],round(r['implied'],3),round(r['m'],3),round(r['target'],3),round(r.get('constant') or 0,3),round(r.get('m3',0),3),round(r.get('real',0),3))for r in eligible if r['ticker']=='WMT'])
    save(name,study)
if __name__=='__main__':
    for s in ['primary','dow']:diagnostic(s)
