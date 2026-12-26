"""Secondary checks. Only the prespecified tests in study.py govern deployment."""
from engine import *
from study import operating,net
from collections import Counter

def auc(pairs):
    a=Counter(x for x,y in pairs if y)
    b=Counter(x for x,y in pairs if not y)
    return sum(i*j*((x>y)+.5*(x==y))for x,i in a.items()for y,j in b.items())/(a.total()*b.total())

def diagnostic(rows):
    known=[r for r in rows if r['actual']]
    def beat(r):
        a=r['actual']
        return value(r['sales'],a['growth'],a['margin'])>r['ev']
    def gap(metric):
        name='implied'+metric.capitalize()
        errors=[r['actual'][metric]-r['estimates'][0][name] for r in known if r['estimates'][0][name] is not None]
        return dict(solved=sum(r['estimates'][0][name] is not None for r in rows),observed=len(errors),
            medianActualMinusImplied=median(errors),above=sum(v>0 for v in errors))
    def p(r):return r['estimates'][0]['prob']
    o=operating(rows,0)
    return dict(n=len(rows),margin=gap('margin'),growth=gap('growth'),actualBeats=sum(map(beat,known)),
        alwaysNoBrier=o['actualBeat'],operating=o,valuationAuc=auc([(r['valuation'],beat(r))for r in known]),
        positiveReturnAuc=auc([(p(r),net(r,10)>0)for r in rows]),
        selected=operating([r for r in rows if r['estimates'][0]['invest']],0))
if __name__=='__main__':
    data=read('audit.json.gz')
    valid=[r for r in data if r['group']!='reference']
    stats=diagnostic(valid)
    stats['byHoldout']={g:diagnostic([r for r in valid if r['group']==g]) for g in ('company','period','joint')}
    save('diagnostics.json',stats)
    print({k:v for k,v in stats.items() if k not in ('byHoldout','operating')})
