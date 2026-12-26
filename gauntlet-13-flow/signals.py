from match import read
from collections import Counter
import re

def classify(prior,current,split):
    old=prior*split
    if not old:return 'new'
    if not current:return 'exit'
    if current>old:return 'add'
    if current<old:return 'trim'
    return 'flat'

def scores(a):
    n=len(a)
    c=Counter(a)
    return {k:v/n for k,v in dict(net=c['new']+c['add']-c['exit']-c['trim'],
            new=c['new'],add=c['add'],trim=-c['trim'],exit=-c['exit']).items()}

def dataset():
    audit={(r['y'],r['cik']):r for r in read('../gauntlet-09/audit.json.gz') if not r['virgin']}
    market={(r['y'],r['cik']):r for r in read('market.json')}
    active=set(read('extra.json'))
    finance=read('raw.json')
    form=read('form.json')
    paired=set(finance)&set(form)
    assert len(paired)>=50
    assert all(finance[c][0]==form[c]['accessions'][1] for c in paired)
    years={}
    for year,d in read('panel.json.gz').items():
        y=int(year)
        passive={c for c,v in d['managers'].items() if re.search('VANGUARD|STATE STREET|GEODE CAPITAL|BLACKROCK',v[0].upper())}
        rows=[]
        for r in d['rows']:
            k=y,r['cik']
            a,m=audit[k],market[k]
            split=m['split']
            assert a['filed']<=f'{y}-12-20'<m['entry']
            votes={}
            for c,(x,z) in r['shares'].items():
                name,acc2,f2,acc3,f3=d['managers'][c]
                assert max(f2,f3)<=f'{y}-12-20'
                if y==2014 and c in paired:
                    assert finance[c][0]==acc3 and form[c]['accessions']==[acc2,acc3]
                    b=finance[c][1].get(r['cusip'],0)
                    prev=b-form[c]['delta'].get(r['cusip'],0)
                    assert [prev,b]==[x,z]
                    x,z=prev,b
                votes[c]=classify(x,z,split)
            u=dict(m,indexExit=m['exit'],**{j:a[j] for j in ('industry','value','mom','m')},**scores(list(votes.values())))
            u['voters']=list(votes)
            u['eligible']={}
            for label,subset in [('active',active-passive),('index',passive),('bothProviders',paired),('others',set(votes)-passive)]:
                v=[v for c,v in votes.items() if c in subset]
                if len(v)>=2:
                    u[label]=scores(v)['net']
                    u['eligible'][label]=set(votes)&subset
            rows.append(u)
        years[y]=rows
    return years
