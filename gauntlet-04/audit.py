from paths import *
import csv
from collections import Counter
def holdings(feed):
    a=read('raw/'+feed)
    vals={}
    for x in a['holdings']:
        if x['putCall'] or x['sshPrnamtType']!='SH' or x['sshPrnamt']<=0:continue
        z=vals.setdefault(x['cusip'],[0,0]);z[0]+=x['value'];z[1]+=x['sshPrnamt']
    return vals
def run():
    base=read('archive/form/2024-0001541617')
    a=holdings('formthirteen')
    assert a==holdings('financeapis') and len(a)==23
    assert sorted(a,key=lambda c:-a[c][0])[:10]==[x[0]for x in base['top']]
    assert base['filing']['accession']==read('raw/financeapis')['provenance']['filings'][0]['accession']==read('raw/formthirteen')['provenance']['q2Filings'][0]['accession']
    assert read('raw/composition')==read('archive/index/composition')
    assert read('raw/coverage')==read('archive/coverage')
    hist=read('capital/annual');frames=list(samples())
    signals=read('signals')
    used=set();count=0;labels=0;keyset=set()
    with np.load('paths.npz')as f:
        prob=(f['logEV']>np.log(f['spot'])[:,None]).mean(axis=1)
    for i,r in enumerate(signals):
        assert r['p']==prob[i] and r['down']>=r['p']>=r['up']
        assert r['value']==sorted(r['value'])
        assert r['last']<=f"{r['year']-1}-12-20"
        used.update(r['annual']);keyset.add((r['year'],r['cik']))
    for j,k in enumerate(['primary','dow']):
        d=read(k);orig=read('raw/'+k);assert orig==read('archive/'+k)
        fund=read('archive/'+('index/' if j else '')+'fund/panel')
        for r in d['rows']:
            cutoff=str(r['year']-1)+'-12-20'
            assert r['date']<=cutoff and r['filed']<=cutoff
            x=fund[r['key']]['provenance']
            for name in ['sales','prior_sales','ebit','shares','cash','debt','minority']:
                assert all(v['filed']<=cutoff for v in x[name])
                count+=len(x[name])
            for name in ['future3_sales','future3_ebit']:
                for v in x.get(name,[]):
                    assert cutoff<v['filed']<=str(r['year']+3)+'-04-01'
                    labels+=1
        for line in d['annual']:
            ls=sorted([r for r in d['rows']if r['year']==line['year']],key=lambda r:(-r['p'],-r['ratio'],r['key']))
            n=len(ls)//3
            spread=(sum(r['factor']for r in ls[:n])-sum(r['factor']for r in ls[-n:]))*999/1001/n
            assert abs(spread-line['spread'])<1e-10
    # Deliberately perturb the future. Production parameters must remain invariant.
    for year in range(2015,2026):
        poison=[v if v['filed']<=f'{year-1}-12-20' else v|{'sales':1e15,'ebit':1e14}for v in hist]
        a,b,c=vintage(year,hist,frames);aa,bb,cc=vintage(year,poison,[(j,r) for j,r in frames if r['year']<=year])
        assert a==aa and b==bb and np.array_equal(c,cc)
        r=next(r for j,r in frames if r['year']==year)
        orig=parameters(r,a,b,.09)[0]
        changed=parameters(r|dict(future3_sales=0,future3_ebit=-5,factor=99),aa,bb,.09)[0]
        assert np.array_equal(orig,changed)
        assert not np.array_equal(orig,parameters(r|dict(m=r['m']+.03),a,b,.09)[0])
    out=dict(annualFileCount=len(hist),ownUsed=len(used),rows=len(signals),distinct=len(keyset),inputFacts=count,forwardFacts=labels,positionsChecked=23,perturbationTests=11)
    save('audit',out);print(out)
    with open('positions.csv','w')as f:
        fields='sample year key ticker cik date spot end filed m ev sales cap p down up rank bucket p10 p50 p90 g10 g50 g90 m10 m50 m90 required_margin gActual mActual grossReturn reason marketNote'.split()
        w=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore');w.writeheader()
        for k in ['primary','dow']:
            d=read(k)
            for r in d['rows']+d['excluded']:
                v=r|dict(sample=k,grossReturn=r['factor']-1)
                if 'p'in r:
                    v['required_margin']=r['need'][1];v['reason']=''
                    for key,vals in zip('pgm',[r['value'],*r['quantiles'][:2]]):v.update(zip([key+x for x in ['10','50','90']],vals))
                w.writerow(v)
if __name__=='__main__':run()
