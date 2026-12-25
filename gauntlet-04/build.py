from inputs import *
from paths import drivers,valuation
from collections import Counter
import os
def make():
    data={n:read(f) for n,f in [('neural','surrogate/summary'),('speed','surrogate/timing'),('audit','audit'),('changes','raw/sources'),('mgr','raw/managers')]}
    data['rates']=[next(o for o in reversed(q['observations'])if o['value']is not None)for q in read('raw/rates')]
    data['ann']={v['accn']:[v['end'],v['filed'],v['url']]for v in read('capital/annual')}
    hist=read('capital/annual');frames=list(samples())
    grid=np.arange(40,201,2)/100
    pairs={y:vintage(y,hist,frames)[2] for y in range(2015,2026)}
    for j,k in enumerate(['primary','dow']):
        d=read(k);d['stress']=read(k+'-stress');d['extra']=read(k+'-widen');d['counts']=dict(Counter(r['reason'] for r in d['excluded']))
        for r in d['rows']:
            g,m,t,h,w,v=drivers(r['params'],pairs[r['year']],r['seed'])
            curves=[]
            for delta in [-.015,0,.015]:
                ev=valuation(r['m'],g,m,t,h,w+delta,v)
                price=(ev*r['sales']-r['debtNet'])/r['cap']
                curves.append((len(ev)-np.searchsorted(np.sort(price),grid,side='right')).tolist())
            assert curves[1][30]==4096*r['p']
            r['curves']=curves
            for field in ['future3_ebit','future3_sales','future_end','future_sales','future_ebit','w8','w12','surprise','reason','real','err']:
                r.pop(field,None)
            r['alloc']={key:[len(a),*np.quantile(a,[.1,.5,.9]).tolist()]for key,a in r['alloc'].items()if a}
        data[k]=d
    data['links']={}
    for y in range(2014,2025):
        for cik in data['mgr']:
            n=str(y)+'-'+cik
            for prefix in ['original','form','filings']:
                path='archive/'+prefix+'/'+n
                if Path(path+'.json').exists():
                    a=read(path)
                    if 'filing'in a or a.get('filings'):
                        v=a.get('filing')or a['filings'][0];data['links'][n]=v['primaryDocUrl']
                    break
    text=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False).replace('</','<\\/')
    Path('Neural-Investing-04.html').write_text(Path('view.html').read_text().replace('$$DATA$$',text))
if __name__=='__main__':make()
