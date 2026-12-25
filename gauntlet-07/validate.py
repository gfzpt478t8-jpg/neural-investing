from study import *
from sensitivity import once
def check():
    results=read('results');data=read('scores');annual={x['accn']:x for x in read('quality/annual')}
    base=read('frozen/market')['results'];checks=0
    assert len(data)==682 and len(results['groups'])==6
    for v in data:
        cutoff=str(v['y'])+'-12-20'
        assert v['date']<=cutoff and v['filed']<=cutoff and v['factor']>0
        assert all(annual[k]['filed']<=cutoff and annual[k]['cik']==v['cik']for k in v['annual'])
        assert abs(v['marginGap']-(v['forecast']-v['need']))<1e-10
        assert abs(v['forecast']-(v['m']-(v['delta']or 0)/2))<1e-10
        for key,d in [('marginGap',0),('gapDown',-.015),('gapUp',.015)]:
            required=v['forecast']-v[key]
            assert abs(valuation(v['m'],v['gHat'],required,1.5,3,v['w']+d,.1)-v['ev']/v['s'])<1e-6
    for g in samples:
        a=[r for r in data if r['group']==g]
        d=results['groups'][g]
        for x in d['annual']:
            ls=[r for r in a if r['year']==x['year']];n=len(ls)//3
            if g in base:
                old=base[g]['annual'][x['year']-2015]
                assert abs(old['quality']-x['lowDebt']['spread'])<1.e-10
                assert abs(old['score']-x['score']['spread'])<1.e-10
            for k in methods:
                q=sorted(ls,key=lambda r:(-r[k],-r['scoreTie'] if k=='score' else 0,r['key']))
                assert [z['ticker']for z in q[:n]]==x[k]['picks']
                for s,p in [('high',q[:n]),('low',q[-n:])]:
                    assert abs(mean(z['factor']*999/1001-1 for z in p)-x[k][s])<1e-10
                checks+=1
            changed=[q|dict(factor=None,M=9000)for q in ls];rank(changed)
            assert all(y['combined']==v['combined']and y['warning']==v['warning']for y,v in zip(changed,ls))
            assert not assess(changed).get('annual')
    assert checks==484
    a=once(data);assert len(a)==527 and len(set(v['cik']for v in a))==116
    assert all(0<=v['combined']<=1 for v in a)
    assert all(q['n']==11 for q in [results['groups'][k]['stats']['topDelta'] for k in samples])
    z=read('api_matches')
    for key,t,dt,acc,calc,raw,tags,src in z['conflicts']:
        if t=='PM':assert abs(calc+annual[acc]['excise']-raw)<.001
        else:assert t=='CL' and key=='capex' and calc==409 and raw==410 and 'ProductiveAssets'in src
    print('Verified',len(data),'dated inputs,',3*len(data),'discounted values,',checks,'portfolio pairs, 44 changed-outcome controls and 33 prior benchmarks.')
if __name__=='__main__':check()
