from inputs import read,key
from signals import cfg,filings,build,insiders
from analysis import growth
from math import isclose
from statistics import mean

result=read('results.json')
assert result['published']==dict(book=[[16,22],[18,20],[18,18]],cash=[[17,22],[18,20],[18,18]])
assert result['coverage']['positions']==522
assert len({(r['y'],r['c']) for r in read('finance.json')})==91
for r in read('finance.json'):assert insiders[r['y']][r['c']]['cluster']
a=build(True)
d=build(False)
for table,n in [(a,3157),(d,3203)]:
    assert len({key(r) for g in table.values() for r in g})==n
    for g in table.values():
        for r in g:
            if 'accession' in r:assert filings[r['accession']]['filed']<r['entry']
            assert r['cap']>0
            for h in cfg['horizons']:
                if r[f'f{h}'] is not None:assert r[f'f{h}']>0 and (r['entry']<r[f'stop{h}'] or (r['entry']==r[f'stop{h}'] and r[f'exit{h}'] and r[f'f{h}']==1))
for k,v in zip(cfg['primary'],[-46.561325,-21.924731,-52.428471]):
    row=result['summary'][k+'_5']
    assert isclose(row['grossSpread'],v,abs_tol=1e-6)
    assert row['disjoint']==[2015,2020] and not row['passGate']
    for cohort in read('cohorts.json.gz')[k+'_5']:
        names=[r for r in a[cohort['year']] if r['ticker'] in cohort['symbols']]
        assert len(names)==cohort['n'] and all(r[k]>0 for r in names)
        assert isclose(growth(names,5,0,False),mean(r['f5'] for r in names))
        assert growth(names,5,30,True)<growth(names,5,10,True)<growth(names,5,0,True)
toy=[dict(f1=2,exit1=True,f2=2),dict(f1=1,exit1=False,f2=3)]
assert growth(toy,2,0,True)==4.5 and growth(toy,2,0,False)==2.5
print('G15 checks passed')
