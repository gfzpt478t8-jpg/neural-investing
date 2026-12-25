"""Rebuild 2024-12-20 quotes and one-year 2025 total returns from historical marks."""
from lock import *
from math import prod
from collections import Counter
def run():
    data=read('quotes.json');cross=read('crosscheck.json')
    filing=read('2024-0001067983.json')['filings'][0]['primaryDocUrl']
    out=[];errors=[];tests=Counter()
    for r in lock():
        t=r['ticker'];q=data[t];sources=[q['source'],filing];notes=[]
        assert not q['splits'] and min(q['close'].values())>0
        spot=round(q['close']['2024-12-20'],2)
        for day,m in cross.get(t,{}).items():
            e=round(q['close'][day]-m['price'],4)
            errors.append(abs(e));tests[day]+=1
            if abs(e)>.01:print('price discrepancy',t,day,e)
        if t in ['LLYVA','LLYVK','FWONK']:
            sources.append('https://www.sec.gov/Archives/edgar/data/1560385/000110465925121236/tm2533345d1_ex99-1.htm')
            if t!='FWONK':
                sources.append('https://www.sec.gov/Archives/edgar/data/2078416/000110465926035278/tm265250d4_ars.pdf#page=10')
                notes.append('Each tracking share exchanged one for one into the same series of Liberty Live Holdings on 2025-12-15. CIK reflects pre-exchange issuer.')
            else:notes.append('Liberty Formula One series C continued after Liberty Live split-off.')
        if t=='SIRI':sources.append('https://www.sec.gov/Archives/edgar/data/908937/000090893724000028/R1.htm')
        factor=q['adjusted']['2025-12-31']/q['adjusted']['2024-12-31']
        raw=q['close']['2025-12-31']/q['close']['2024-12-31']
        if 'prev' in q:
            divs=q['dividends'].copy()
            implied=raw*prod(1/(1-v/q['prev'][day])for day,v in divs.items())
            if abs(factor-implied)>1e-4:print('adjustment mismatch',t,factor,implied)
            if t in ['AON','CB']:
                divs.update({'CB':{'2025-09-12':.97,'2025-12-12':.97},'AON':{'2025-11-03':.745}}[t])
                sources.append({'CB':'https://stockanalysis.com/stocks/cb/dividend/','AON':'https://ir.aon.com/dividends?l=50'}[t])
                corrected=raw*prod(1/(1-v/q['prev'][day])for day,v in divs.items())
                print(t,'uncorrected',factor,'corrected',corrected)
                factor=corrected
                notes.append('Rebuilt adjusted return from closes and all four dividends. Yahoo dividend list omits '+('September and December'if t=='CB'else 'November')+'. Reinvestment uses ex-dividend adjustment to prior close.')
        momentum=q.get('momentum',{})
        mom=momentum['2024-11-29']/momentum['2023-12-29']-1 if momentum and all(momentum.values())else None
        out.append(dict(r,spot=spot,date='2024-12-20',factor=factor,mom=mom,sources=sources,notes=' '.join(notes)))
    print('Checks',tests,max(errors),'returns',len(out),'momentum',sum(r['mom']!=None for r in out))
    assert len(out)==30 and len(set(r['cusip'] for r in out))==30
    save('prices.json',out)
if __name__=='__main__':run()
