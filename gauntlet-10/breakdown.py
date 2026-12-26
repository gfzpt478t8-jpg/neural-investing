"""Split gross P&L without changing position size, then reconcile hedge scaling."""
from study import ROOT,get,save,arrays,tails,res,stats,np

def split(rows, signal):
    rank,industry,_=arrays(rows)
    f=np.array([r['factor'] for r in rows])
    w=tails(rank(signal),10)
    means=(industry.T@f)/industry.sum(0)
    between=w@industry@means
    within=w@(f-industry@means)
    hedge=res(w,industry)
    scale=(hedge@f)-within
    assert abs(between+within-w@f)<1e-10
    return dict(between=between,within=within,scale=scale,gross=w@f,
                industryGross=hedge@f)

if __name__=='__main__':
    data=get(ROOT/'audit.json.gz')
    out={}
    for signal in ('gap','naive'):
        annual=[split(sorted([r for r in data if r['y']==y and not r['virgin']],
                             key=lambda r:r['cik']),signal) for y in range(2014,2025)]
        out[signal]=dict(annual=annual,summary={k:stats([r[k] for r in annual]) for k in annual[0]})
        print(signal,{k:round(s['avg'],5) for k,s in out[signal]['summary'].items()})
    save('breakdown.json',out)
