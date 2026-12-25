"""Recompute annual spreads without distributing factor files."""
import analyze as a
for name in ('primary','dow'):
    d=a.read(name)
    rows=a.read('frozen/'+name)['rows']
    mom=a.read('momentum/panel')
    for s in d['annual']:
        b=[r for r in rows if r['year']==s['year']]
        for r in b:r['mom']=mom[r['key']]['mom']
        assert all(r['mom'] is not None for r in b)
        a.controls(b)
        adj=a.calc(b,'resid')
        results=a.calc(b)|dict(adjust=adj['spread'],avoidAdjust=adj['avoid'])
        for k in ['m','quality','value','mom','combo']:results[k]=a.calc(b,k)['spread']
        for k,v in results.items():assert abs(s[k]-v)<1e-10
    for k in d['stats']:
        got=a.stats([s[k]for s in d['annual']])
        assert all(abs(v-d['stats'][k][q])<1e-10 for q,v in got.items())
    print(name,len(rows),'annual observations verified')
