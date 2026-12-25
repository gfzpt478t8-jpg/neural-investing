"""Run from engine after building paths.so: python walk/parity.py"""
import os
import sys
import json
from walk import HERE, simulate, years, caps, np
os.chdir(HERE.parent)
sys.path.insert(0,str(HERE.parent))
import models

def top3(ranks, skip=None):
    return {y: sorted((s for s in candidates if s!=skip),key=lambda s:-candidates[s])[:3] for y,candidates in ranks.items()}

def main():
    panel = json.loads((HERE/'scores.json').read_text())
    rows={(int(y),t):v for y,group in panel.items() for t,v in group.items() if 'skip' not in v}
    x=np.array([(r['g'],r['sigma'],.10) for r in rows.values()])
    ref=models.reference()
    methods,_=models.train(ref)
    rank={k:{y:{} for y in years} for k in ('A','B','C','D','E','independent','sales')}
    for (y,t),r in rows.items():
        rank['independent'][y][t]=r['proxy_to_cap']
        rank['sales'][y][t]=r['sales_to_cap']
    stats={}
    for k,f in methods.items():
        result, fallback=f(x)
        for ((y,t),r),multiple in zip(rows.items(),result[:,1]):
            rank[k][y][t]=multiple*r['sales_to_cap']
        rel=[abs(rank[k][y][t]/rank['independent'][y][t]-1) for y,t in rows]
        choices=top3(rank[k])
        stats[k]=dict(cagr_net_10bp=simulate(choices,.001)['cagr'],fallback=fallback,
                      max_abs_rel_vs_independent=max(rel),
                      matching_top3_years=sum(set(choices[y])==set(top3(rank['independent'])[y]) for y in years))
    jack={s:simulate(top3(rank['independent'],s),.001)['cagr']-simulate(top3(rank['sales'],s),.001)['cagr'] for s in caps}
    out=dict(eligible_rows=len(rows),out_of_box=int(models.outside(x).sum()),vs_seed5501=stats,
             leave_one_out_cagr_gap_vs_sales=jack)
    print(json.dumps(out,indent=2))
    (HERE/'parity.json').write_text(json.dumps(out,indent=2))
if __name__=='__main__':
    main()
