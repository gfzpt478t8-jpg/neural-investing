from collections import defaultdict
from random import Random
from math import isclose,ceil
from study import weights,score,auc
from inputs import read,save,cfg,reconcile
from recovery import predict

data=read('audit.json.gz')
results=read('results.json')
assert not results['passGate']
assert weights([1,1,1])==[1/3]*3
assert auc([1],[1])==.5 and auc([1],[0])==1 and auc([0],[1])==0
assert len(data)==len({(r['y'],r['cik'])for r in data})
assert len(data)==len({(r['y'],r['ticker'])for r in data})
pred,_=predict()
assert len(pred)==len(data)
for r,p in zip(data,pred):
    assert dict(r,**p)==r and 'factor' not in p and 'improve' not in p
    assert r['end']<=r['filed']<=str(r['y'])+'-03-25'
    assert r['factor']>0
ref={r['cik'] for r in data if r['group']=='reference'}
assert all(r['cik'] not in ref for r in data if r['group'] in ('company','joint'))
assert all((r['y']>=2017)==(r['group'] in ('period','joint'))for r in data)
validation=[r for r in data if r['group']!='reference']
for bps in cfg['bps']:
    s=results[str(bps)]['validation']
    high=[r for r in validation if r['factor']>=1.2/(1-bps/10000)**2]
    low=[r for r in validation if r['factor']<=.8/(1-bps/10000)**2]
    assert len({r['cik'] for r in low})==s['lossCIKs']>=100
    assert len({r['cik'] for r in high})==s['winnerCIKs']>=100
    a,b=([score(r,'all') for r in g]for g in (high,low))
    assert isclose(sum((x>y)+.5*(x==y)for x in a for y in b)/len(a)/len(b),s['auc'])
    assert not results[str(bps)]['passed']
for g,v in dict(company=-.0419481,period=.0180139,joint=.0157276).items():
    assert isclose(results['10']['holdouts'][g]['excess'],v,abs_tol=.000001)
for y in cfg['formation']:
    for g in ('company','period','joint','reference'):
        rows=[r for r in data if r['y']==y and r['group']==g]
        if rows:assert isclose(sum(weights([score(r,'all') for r in rows])),ceil(len(rows)/3))
# Resample complete issuer histories. Calendar periods stay fixed.
hist=defaultdict(list)
for r in validation:hist[r['cik']].append((score(r,'all'),r['factor']*.999**2-1))
blocks=list(hist.values())
rng=Random(18)
samples=[]
for _ in range(2000):
    draw=[v for block in rng.choices(blocks,k=len(blocks)) for v in block]
    samples.append(auc([s for s,x in draw if x>=.2],[s for s,x in draw if x<=-.2]))
samples.sort()
docs=read('accessions.json.gz')
api=read('finance.json')
links=sum(bool(set(r['accessions']) & set(docs[str(r['y'])][r['c']])) for r in api)
report=dict(issuerBootstrapAuc95=[samples[50],samples[1949]],issuers=len(hist),verifiedScores=len(pred),
            partialInsiderPages=len(api),insiderPagesMatchingAtLeastOneAccession=links,providers=reconcile()[1])
save('checks.json',report)
print(report)
