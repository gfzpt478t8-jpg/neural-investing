from math import isclose
from engine import *
from study import select

rows=read('audit.json.gz')
results=read('results.json')
pred,report=predict()
assert len(pred)==len(rows)==len({(r['y'],r['cik'])for r in rows})
assert len(rows)==len({(r['y'],r['ticker']) for r in rows})
assert all(dict(r,**p)==r and 'actual' not in p and 'factor' not in p for r,p in zip(rows,pred))
assert not results['passGate']
marks=read('marks.json.gz')
px=read(B+'prices.json.gz')
anchors=read(B+'anchors.json.gz')
v=0
for y in cfg['years']:
    hist=history(y)
    assert all(int(p[0])%2==0 for p in hist)
    dates={r['id']:r['filed'] for j in range(2014,min(y,2017))for r in filings(j)}
    assert max(dates[p[6]]for p in hist)<f'{y}-01-01'
    for r in rows:
        if r['y']!=y:continue
        start=px['calendar'][str(y)]
        assert marks['dates'][str(y)]<=f'{y}-03-25'<start
        assert anchors[str(y)]['cutoff']<=f'{y}-03-25'
        assert r['filed']<=f'{y}-03-25'
        if r['actual']:assert r['actual']['filed']>start
        assert r['factor']>0
        level,sc=scenarios(r,hist)
        assert not {p[2] for p in sc}.intersection(p[6]for p in hist if p[0]==r['cik'])
        for w,e in zip(cfg['rates'],r['estimates']):
            for g,m in [(e['impliedGrowth'],e['margin']),(e['growth'],e['impliedMargin'])]:
                if None not in (g,m):
                    assert isclose(value(r['sales'],g,m,w),r['ev'],rel_tol=1e-8,abs_tol=1e-6)
                    v+=1
for g,b,a in [('company',.105946,.120289),('period',-.042442,-.226140),('joint',-.002636,-.156484)]:
    sample=results['holdouts']['10'][g]['performance']
    assert abs(sample['engine']['net']-a)<1e-6 and abs(sample['all']['net']-b)<1e-6
    assert all(sample[k]['n']==sample['engine']['n'] for k in ('matched','valuation','momentum','profitability'))
revenue=read('revenue.json')
selected=[r for r in rows if r['group']!='reference' and r['estimates'][0]['invest']]
matched=[]
for r in selected:
    for end,acc,usd in revenue.get(r['cik'],[]):
        if (end,acc)==(r['end'],r['id']) and usd is not None:
            matched.append(isclose(usd/1e6,r['sales'],abs_tol=.001))
check=dict(report,rows=len(rows),inverseChecks=v,selected=len(selected),revenueIssuerResponses=len(revenue),
    revenueRequested=len({r['cik'] for r in selected}),comparable=len(matched),agreed=sum(matched))
print(check)
save('checks.json',check)
