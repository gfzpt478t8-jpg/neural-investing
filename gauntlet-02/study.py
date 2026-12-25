from prepare import read,save,Path
import statistics as st
from valuation import evaluate
def run():
    x=read('panel');v=read('valuations')
    universe=Path('names.txt').read_text().split()
    weights=sorted(read('altimeter')['holdings'],key=lambda x:-x['value'])
    assert len(set(universe))==len(weights)==31
    rank=sorted(x,key=lambda s:-v[s]['score'])
    cheap=sorted(x,key=lambda s:-x[s]['sales']/x[s]['cap'])
    portfolios=dict(DCF=rank[:5],Sales=cheap[:5],Eligible=list(x),Full=universe,SPY=['SPY'],Cash=['USD'])
    results={};ret={**read('ret/returns'),**read('events/returns'),'USD':dict(factor=1.,factor2022=1.)}
    assert set(ret)==set(universe)|{'USD','SPY'}
    unknown=['ME','FTCH','CZOO']
    for name,p in portfolios.items():
        byfee={}
        for fee in (0,10,50):
            c=fee*.0001 if name!='Cash' else 0
            net=(1-c)/(1+c)
            first=net*st.mean(ret[s]['factor2022'] for s in p)-1
            floor=net*st.mean(ret[s]['factor'] for s in p)-1
            byfee[str(fee)]=dict(year=first,total=floor,cagr=(1+floor)**.25-1,
                full_recovery_scenario=floor+net*len(set(p)&set(unknown))/len(p))
        results[name]=dict(members=p,fees=byfee,uncertain=sorted(set(p)&set(unknown)))
    fut=read('future')
    def forecast(syms):
        def errors(fn):
            return [abs((1+fn(s))/(1+fut[s]['realized'])-1) for s in syms]
        return dict(n=len(syms),flat=st.median(errors(lambda s:0)),model=st.median(errors(lambda s:x[s]['g'])),
           trend=st.median(errors(lambda s:fut[s]['trend'])) if all(fut[s]['trend']!=None for s in syms) else None)
    tests={}
    for w in (.08,.10,.12):
        for dm in (-.05,0,.05):
            # For the common downside ranking stress use a minimum 1% mature margin.
            order=sorted(x,key=lambda s:-evaluate(x[s],w,max(.01-x[s]['margin'],dm)))[:5]
            tests[str((w,dm))]=dict(top=order,first=st.mean(ret[s]['factor2022'] for s in order)*.999/1.001-1)
    kept=[s for s in universe if s not in ['XM','ML','ME','FTCH','CZOO']]
    save('study',dict(results=results,forecast=forecast(list(x)),paired=forecast([s for s in x if fut[s]['trend']!=None]),
        firms=rank,stress=tests,omitting_five_2022=st.mean(ret[s]['factor2022'] for s in kept)*.999/1.001-1))
if __name__=='__main__':run()
