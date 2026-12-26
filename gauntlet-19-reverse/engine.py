"""Reconstruct enterprise value and compare with historical operating scenarios."""
from datetime import date
from math import log
from statistics import median, mean
from pathlib import Path
import gzip,json
from dcf import value,implied_growth,implied_margin
from providers import reconcile

P=Path(__file__).resolve().parent
A='../gauntlet-17-veto/'
B='../gauntlet-18-recovery/'
def read(n):
    with (gzip.open if n.endswith('.gz') else open)(P/n) as f:return json.load(f)
def save(n,x):
    data=json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
    (P/n).write_bytes(gzip.compress(data,mtime=0) if n.endswith('.gz') else data+b'\n')
cfg=read('protocol.json')
def days(a,b):return (date.fromisoformat(a)-date.fromisoformat(b)).days
def valid(a):
    return (a['sales'] or 0)>=50 and a['ebit'] is not None and abs(a['ebit'])<=a['sales']
def margin(a):return a['ebit']/a['sales']
def clip(x,a,b):return min(b,max(a,x))

def filings(y):
    return read((A if y<=2018 else B)+f'facts{y}.json.gz')

def latest(y):
    cutoff=f'{y}-03-25'
    out={}
    for r in filings(y):
        c=r['cik']
        if r['filed']>cutoff or days(cutoff,r['end'])>450:continue
        if c not in out or (r['end'],r['filed'])>(out[c]['end'],out[c]['filed']):out[c]=r
    return out

def history(y):
    out=[]
    for yr in range(2014,min(y,2017)):
        for c,r in latest(yr).items():
            a,b=r['now'],r['prior']
            if int(c)%2 or not valid(a) or not valid(b) or not r['priorEnd'] or not 330<=days(r['end'],r['priorEnd'])<=400:continue
            out.append((c,r['industry'],margin(b),log(b['sales']),clip(a['sales']/b['sales']-1,-.5,.75),
                        clip(margin(a)-margin(b),-.20,.20),r['id']))
    return out

def scenarios(r,hist):
    c,i=r['cik'],r['industry']
    m,s=r['margin'],log(r['sales'])
    for level in (1,10,100):
        pool=[p for p in hist if p[0]!=c and p[1]//level==i//level]
        if len(pool)>=20:break
    nearest=sorted(pool,key=lambda p:(abs(m-p[2])+.03*abs(s-p[3]),p[6]))[:60]
    return level,[(p[4],clip(.75*m+.25*p[2]+p[5],-.5,.5),p[6]) for p in nearest]

def estimate(r,sc,wacc):
    s,e=r['sales'],r['ev']
    g=median(v[0]for v in sc)
    m=median(v[1]for v in sc)
    gaps=[clip((value(s,a,b,wacc)-e)/r['cap'],-1,2)for a,b,_ in sc]
    up=mean(max(0,z)for z in gaps)
    down=mean(max(0,-z)for z in gaps)
    p=mean(z>0 for z in gaps)
    return dict(growth=g,margin=m,impliedGrowth=implied_growth(s,e,m,wacc),
        impliedMargin=implied_margin(s,e,g,wacc),prob=p,up=up,down=down,score=up-down,
        invest=p>=.60 and up>0 and up>=1.5*down,
        persistence=value(s,0,r['margin'],wacc)>e)

def predict():
    px=read(B+'prices.json.gz')
    prices=read('marks.json.gz')
    anchors=read(B+'anchors.json.gz')
    votes,report=reconcile()
    out=[]
    for y in cfg['years']:
        hist=history(y)
        k=str(y)
        for c,r in latest(y).items():
            a,t=r['now'],r['ticker']
            f=anchors[k]['links'].get(t)
            q=px['quotes'].get(t,{})
            mark=prices['prices'].get(t,{}).get(k)
            prior,dec=px['calendar'][str(y-1)],px['december'][k]
            if not f or not mark or prior not in q or dec not in q or not valid(a):continue
            sh=a['shares'] or a['weighted']
            if (sh or 0)<=0 or (a['assets'] or 0)<50 or None in (a['debt'],a['cash']):continue
            if a['weighted'] and not .1<=sh/a['weighted']<=10:continue
            cap=mark*f['scale']*sh
            ev=cap+a['debt']+(a['pref'] or 0)-a['cash']
            if ev<=0 or cap<.01*(a['equity'] or 0):continue
            row=dict(cik=c,y=y,ticker=t,cusip=f['cusip'],owners=votes[y][f['cusip']],id=r['id'],end=r['end'],
                filed=r['filed'],industry=r['industry'],sales=a['sales'],margin=margin(a),cap=cap,ev=ev,
                valuation=a['ebit']/ev,momentum=q[dec][1]/q[prior][1]-1,profitability=a['ebit']/a['assets'],
                group=('joint' if int(c)%2 else 'period') if y>=2017 else ('company' if int(c)%2 else 'reference'))
            level,sc=scenarios(row,hist)
            row.update(level=level,peers=len(sc),estimates=[estimate(row,sc,w) for w in cfg['rates']])
            out.append(row)
    return out,report

def outcomes(rows):
    px=read(B+'prices.json.gz')
    for y in cfg['years']:
        future=filings(y+1)
        for r in rows:
            if r['y']!=y:continue
            start,end=[px['calendar'][str(t)] for t in (y,y+1)]
            q=px['quotes'][r['ticker']]
            r['factor']=q[end][1]/q[start][1] if start in q and end in q else None
            if r['factor'] is None and r['ticker']=='SIBN' and y==2019:
                r['factor']=11.95/18.84
            after=next((x for x in future if x['cik']==r['cik'] and 330<=days(x['end'],r['end'])<=400 and x['filed']>start),None)
            r['actual']=None
            if after:
                a=after['now']
                if (a['sales'] or 0)>0 and a['ebit'] is not None:
                    r['actual']=dict(id=after['id'],filed=after['filed'],growth=a['sales']/r['sales']-1,margin=margin(a))

if __name__=='__main__':
    rows,report=predict()
    outcomes(rows)
    print(report,len(rows),sum(r['factor'] is None for r in rows))
    save('audit.json.gz',rows)
