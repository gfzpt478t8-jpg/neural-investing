from study import *
def once(rows):
    seen=set();out=[]
    for r in rows:
        k=r['y'],r['cik']
        if k not in seen:out.append(r.copy());seen.add(k)
    for y in range(2015,2026):rank([v for v in out if v['year']==y])
    return out
def metrics(a):
    d=assess(a,True)
    return dict(n=len(a),delta=d['stats']['topDelta']['avg'],losses=d['cheap']['flagged']['loss'],flags=d['cheap']['flagged']['n'],extra=d['cheap']['extra'])
def main():
    data=read('scores');allrows=once(data);out={}
    for g in samples+['once','new']:
        a=allrows if g=='once'else [r.copy()for r in data if r['group']==g]
        if g=='new':
            old={(r['y'],r['cik'])for r in data if r['group']!='fundsmith'}
            a=once([r for r in data if r['group']=='fundsmith' and (r['y'],r['cik'])not in old])
        h={'regular':metrics(a)}
        for label,excluded in [('air2020',lambda r:r['industry']==45 and r['year']==2020),('airlines',lambda r:r['industry']==45),('no2020',lambda r:r['year']==2020)]:
            h[label]=metrics([r for r in a if not excluded(r)])
        h['positiveGap']=sum(r['marginGap']>0 for r in a)
        h['needAboveOne']=sum(r['need']>1 for r in a)
        h['noQuality']=sum(r['countQ']==0 for r in a)
        h['complete']=sum(r['countQ']+r['countD']==7 for r in a)
        h['withHistory']=sum(r['countD']>=2 for r in a)
        # Compare using a lower-data specification, without changing primary rankings.
        diff=[]
        for y in range(2015,2026):
            sub=[r for r in a if r['year']==y]
            ranks=[percentile(sub,k)for k in ('lowDebt','roic','conversion','marginGap')]
            for j,r in enumerate(sub):r['lite']=(ranks[0][j]+mean([ranks[1][j],ranks[2][j]])+r['durability']+ranks[3][j])/4
            n=len(sub)//3;diff.append(net(order(sub,'lite')[:n])-net(order(sub,'lowDebt')[:n]))
        h['lite']=summarize(diff)
        h['recovery']={}
        for label,warn in [('weak',True),('strong',False)]:
            ls=[r for r in a if r['cheap']and r['delta']!=None and r['delta']<0 and r['countD']>=2 and r['warning']==warn and r['y']<=2022]
            known=[r for r in ls if r['M']!=None]
            h['recovery'][label]=dict(n=len(ls),observed=len(known),recovered=sum(r['M']>=r['m']-r['delta']for r in known))
        out[g]=h
    save('sensitivity',out)
    print('Berkshire',[(k,v['flags'],v['losses'],v['extra']['avg'])for k,v in out['berkshire'].items() if k in ['regular','air2020','airlines','no2020']])
    print('Combined',out['once']['recovery'])
if __name__=='__main__':main()
