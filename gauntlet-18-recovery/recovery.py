"""Formation-time predictions. Price and next filing outcomes attached separately."""
from collections import defaultdict,Counter
from datetime import date
from inputs import cfg,read,load,save,flags,trend,facts,reconcile

def lag(a,b):
    return (date.fromisoformat(a)-date.fromisoformat(b)).days

def margin(a):
    if (a['sales'] or 0)>0 and a['ebit'] is not None:return a['ebit']/a['sales']

def fcf(a):
    if None not in (a['cfo'],a['capex']):return a['cfo']-a['capex']

def signal(r,x,price,insider):
    a,b=r['now'],r['prior']
    m,n=margin(a),margin(b)
    i,j=x['now'],x['prior']
    s=dict.fromkeys(cfg['signals'])
    if None not in (a['gross'],i['sga'],m,n):
        s['leverage']=a['gross']>0 and i['sga']/a['sales']>=.15 and m<n
    if i['inventory'] is not None and min(j['inventory'] or 0,b['sales'] or 0)>0:
        s['inventory']=i['inventory']/a['sales']<j['inventory']/b['sales']
    if (b['capex'] or 0)>0 and None not in (fcf(a),fcf(b)):
        s['capex']=a['capex']<=.85*b['capex'] and a['cfo']>=b['cfo']
    due=a['currentDebt'] if a['currentDebt'] is not None else i['due1']
    years=None
    if None not in (due,a['cash'],fcf(a)):
        years=1 if i['due2'] is None else 2
        s['runway']=a['cash']+years*fcf(a)>=due+(i['due2'] or 0)
    s['insider']=insider
    shares=a['shares'] or a['weighted']
    if None not in (a['debt'],a['cash'],m,n):
        ev=price*shares+a['debt']-a['cash']
        if ev>0:s['expectations']=n>0 and m<n and .75*n*a['sales']/ev>=.1
    return s,years

def latest(y):
    cut=f'{y}-03-25'
    out={}
    for r in facts(y):
        if r['filed']>cut or lag(cut,r['end'])>450:continue
        c=r['cik']
        if c not in out or (r['end'],r['filed'])>(out[c]['end'],out[c]['filed']):out[c]=r
    return out

def predict():
    insider=read('insiders.json.gz')['rows']
    anchor=read('anchors.json.gz')
    extra=read('extras.json.gz')
    votes,coverage=reconcile()
    rows=[]
    for y in cfg['formation']:
        k=str(y)
        book=latest(y)
        sector=defaultdict(dict)
        for c,r in book.items():
            if v:=trend(r):sector[r['industry']][c]=v
        for c,r in book.items():
            t=r['ticker']
            link=anchor[k]['links'].get(t)
            a,b=r['now'],r['prior']
            if not link or min(a['sales'] or 0,a['assets'] or 0,a['shares'] or a['weighted'] or 0)<=0:continue
            checks=flags(r,[v for other,v in sector[r['industry']].items() if other!=c])
            risk=[key for key,v in checks.items() if v]
            if (a['ebit'] or 0)<0:risk.append('loss')
            if (fcf(a) or 0)<0:risk.append('negativeFCF')
            if a['sales']<(b['sales'] or 0):risk.append('salesDown')
            m,n=margin(a),margin(b)
            if None not in (m,n) and m<=n-.02:risk.append('marginDown')
            if not risk:continue
            active=insider[k].get(c,{}).get('conviction',False)
            s,h=signal(r,extra[r['id']],link['p'],active)
            if sum(v is not None for v in s.values())<3:continue
            group=('joint' if int(c)%2 else 'period') if y>=2017 else ('company' if int(c)%2 else 'reference')
            rows.append(dict(cik=c,y=y,ticker=t,id=r['id'],filed=r['filed'],end=r['end'],margin=m,
                             group=group,unitRisk=(a['equity'] or 0)>100*link['p']*(a['shares'] or a['weighted']),signals=s,risk=risk,years=h,owners=votes[y][link['cusip']],cusip=link['cusip']))
    return rows,coverage

def outcomes(rows,coverage):
    market=read('prices.json.gz')
    future=defaultdict(list)
    for y in range(2015,2021):
        for r in facts(y):future[y-1,r['cik']].append(r)
    old={r['cik'] for r in load('audit.json.gz') if r['cheap']}
    gaps={(t,y) for _,t,y in read('gaps.json')}
    missing=[]
    for r in rows:
        y,c,t=r['y'],r['cik'],r['ticker']
        q=market['quotes'][t]
        start,end=[market['calendar'][str(i)] for i in (y,y+1)]
        factor=None
        if start in q and end in q:factor=q[end][1]/q[start][1]
        else:
            missing.append([t,y])
            fallback=read('fallback.json')
            assert (t,y)==(fallback['ticker'],fallback['year'])
            a,b=fallback['monthlyAdjusted'].values()
            assert abs(a-q[start][1])<.01
            factor=b/a
        after=next((x for x in future[y,c] if 330<=lag(x['end'],r['end'])<=400 and x['filed']>start),None)
        improve=None
        if after and None not in (margin(after['now']),r['margin']):improve=margin(after['now'])>r['margin']
        r.update(factor=factor,improve=improve,nextId=after['id'] if after else None,prior=c in old,gap=(t,y) in gaps)
    save('audit.json.gz',rows)
    save('coverage.json',dict(coverage,fallback=missing,selected=len(rows),groups=Counter(r['group'] for r in rows),
         observed={k:sum(r['signals'][k] is not None for r in rows) for k in cfg['signals']},
         positives={k:sum(r['signals'][k] is True for r in rows)for k in cfg['signals']},
         years=Counter(str(r['years']) for r in rows),owned=sum(r['owners']>0 for r in rows)))
if __name__=='__main__':outcomes(*predict())
