from cohort import *
def history():
    groups={}
    for year in (2019,2020,2022,2024):
        cut=f'{year}-12-31'
        results={}
        for s,a in cohort(cut)[0].items():
            rows=json.load(open(f'data/{s}-revenue.json'))['rows']
            target=next((v for v in rows if days(v[0],a[-1][1])==1 and valid(v)),None)
            if not target or target[2]<=cut or target[2]>'2026-12-25': continue
            sales=np.array([[r[3] for r in a]],float)
            g,sigma,_=features(sales)[0]
            ratio=target[3]/sales[0,-1]
            results[s]=dict(latest_filing=a[-1][2],target_date=target[1],target_filing=target[2],
                 forecast_error=abs(np.exp(g)/ratio-1),flat_error=abs(1/ratio-1),
                 covered=bool(abs(np.log(ratio)-g)<=1.6448536269514729*sigma),
                 ended_by_cut=target[1]<=cut)
        groups[cut]=results
    def stats(r):
        return dict(n=len(r),model_mdape=np.median([v['forecast_error'] for v in r]),
                baseline_mdape=np.median([v['flat_error'] for v in r]),
                coverage=np.mean([v['covered'] for v in r]),hits=sum(v['covered'] for v in r))
    all_rows=[v for g in groups.values() for v in g.values()]
    summary={k:stats(list(g.values())) for k,g in groups.items()}
    summary['pooled']=stats(all_rows)
    summary['future_end_only']=stats([v for v in all_rows if not v['ended_by_cut']])
    print(summary)
    Path('history.json').write_text(json.dumps(dict(summary=summary,detail=groups),indent=2))
    margins={}
    for s,a in cohort()[0].items():
        v=json.load(open(f'check/{s}.json'))['rows'][-1]
        assert v[1]==a[-1][5]
        if len(v[3])==len(v[4])==1:
            margins[s]=(v[3][0]-v[4][0])/a[-1][3]
    print('margin',len(margins),sum(v<=0 for v in margins.values()),np.percentile(list(margins.values()),[10,50,90]))
    Path('margins.json').write_text(json.dumps(margins,indent=2))
if __name__=='__main__':history()
