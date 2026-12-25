"""Look-ahead stress for share-count drift only. No inputs flow back into signal."""
from prepare import *
from valuation import evaluate
from statistics import median,mean
import itertools
def check():
    x=read('panel');t=read('study');raw=read('price/entry_20211231');v=read('valuations')
    ret={**read('ret/returns'),**read('events/returns')}
    deltas={};score={};sale={}
    for s,a in x.items():
        factor=raw[s]['implied_shares_check_only']/(a['shares']*1e6)
        deltas[s]=factor-1
        score[s]=(v[s]['base']['ev']-a['net'])/(a['cap']*factor)-1
        sale[s]=a['sales']/(a['cap']*factor)
    def high(d):return sorted(d,key=d.get,reverse=True)[:5]
    def perf(five,k):return mean(ret[s][k]for s in five)*.999/1.001-1
    def portfolios(a):
        return dict(members=a,year=perf(a,'factor2022'),four_floor=perf(a,'factor'))
    p=t['firms'][:5]
    four=perf(p,'factor');year=perf(p,'factor2022')
    allsets=list(itertools.combinations(x,5))
    # Historical scenario floors only for baskets with ME.
    counts={key:sum(perf(z,k)>=value-1e-12 for z in allsets) for key,k,value in [('year','factor2022',year),('four_floor','factor',four)]}
    checks=dict(share_drift=deltas,changed_share_dcf=portfolios(high(score)),changed_share_sales=portfolios(high(sale)),
        all_baskets=len(allsets),at_least_as_high=counts,full_2022=t['results']['Full']['fees']['10']['year'],
        sensitivity_note='Only a check using later cap estimates. Other balance-sheet changes held fixed. Basket distribution is descriptive, not a significance test.',
        blind_review='Separate blind comparison did not complete. Lead ran deterministic basket and stress controls.')
    save('diagnostic',checks);print(checks)
if __name__=='__main__':check()
