from prepare import *
from valuation import *
from statistics import median,mean
def run():
 x=read('panel');v=read('valuations');fut=read('future');obs=read('edgar')
 outcomes={**read('ret/returns'),**read('events/returns')}
 def perf(p,k='factor'):
    return mean(outcomes[s][k] for s in p)*.999/1.001-1
 def test(p):
    return dict(names=p,year=perf(p,'factor2022'),four_floor=perf(p),missing=sorted(set(p)&set(['ME','CZOO','FTCH'])))
 r=read('study')
 five=r['firms'][:5]
 bench=perf(['SPY'])
 drop={s:test([t for t in r['firms'] if t!=s][:5]) for s in five}
 cases={s:test(a['top']) for s,a in r['stress'].items()}
 data={}
 for s,t in x.items():
    fy,y,o=pieces(obs[s]['ebit'],'2023-06-30','2022'+t['period'][4:])
    actual=(fy['value']+y['value']-o['value'])/(t['sales']*(1+fut[s]['realized']))
    model=t['m0']*.8+.2*t['margin']
    data[s]=dict(actual=actual,model=model,absolute_error=abs(actual-model),
        flat_error=abs(actual-t['m0']),input_ebit=[fy,y,o])
 churn=dict(model=median(d['absolute_error'] for d in data.values()),flat=median(d['flat_error'] for d in data.values()))
 alt={}
 for k,h in [('one_set',lambda a:{**a,'turn':2,'margin':.23}),
    ('flat_growth',lambda a:{**a,'g':.05}),('margin_persistence',lambda a:{**a,'margin':max(.01,a['m0'])})]:
    alt[k]=test(sorted(x,key=lambda s:-evaluate(h(x[s])))[:5])
 out=dict(ebit=data,errors=churn,remove_and_replace=drop,cases=cases,alternatives=alt,
        beats_spy=sum(y['four_floor']>bench for y in cases.values()),
        positive=[s for s in v if v[s]['score']>0],n_growth=sum(bool(z['roots']['10']['g']) for z in v.values()),
        n_margin=sum(bool(z['roots']['10']['m']) for z in v.values()))
 save('robust',out)
 print(churn,out['beats_spy'],out['n_growth'],out['n_margin']);print(drop);print(alt)
if __name__=='__main__':run()
