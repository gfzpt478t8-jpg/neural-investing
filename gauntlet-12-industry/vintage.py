import os,json,sys
from pathlib import Path
from statistics import mean
P=Path(__file__).resolve().parent
G=P.parent/'gauntlet-09'
sys.path[:0]=[str(G),str(G/'invest')]
from model import nearest,forecast,days
from peers import panel
from replay import derive

def get(n):
    return json.loads((P/(n+'.json')).read_bytes())

def old():
    tick={}
    for x in json.load(open(sys.argv[1])).values():
        tick.setdefault(str(x['cik_str']),x['ticker'])
    facts=get('../d12')
    out=[]
    cut='2013-12-20'
    for cik,ls in book.items():
        t=tick.get(cik)
        if not t or t not in get('targets') or cik in blocked['market'] or t in blocked['ticker']:continue
        r=max((x for x in ls if x['filed']<=cut),key=lambda x:x['end'],default=None)
        if not r or days(cut,r['end'])>450 or r['s']<50 or abs(r['m'])>1:continue
        lag=nearest(ls,r['end'],-1,cut)
        if not lag:continue
        a=facts.get(r['id'],{})
        b=facts.get(lag['id'],{})
        v=derive({},a)
        out.append(dict(r,ticker=t,lag=lag['id'],priorS=lag['s'],g=r['s']/lag['s']-1,
                        capex=v['capex'],priorCapex=derive({},b)['capex'],cash=v['cash'],
                        shares=a.get('CommonStockSharesOutstanding'),debt=v['debt'],scope=v['debtScope']))
    return out

def assemble(recent,weighted=False):
    suffix='25' if recent else ''
    prices=get('prices'+suffix)
    flow=get('flows'+suffix)
    q=get('quotes26' if recent else 'quotes14')
    rate=get('rate26' if recent else 'rate')
    cut='2026-03-25' if recent else '2013-12-20'
    assert rate['asOf']==cut and rate['observations'][-1]['date']<=cut
    assert max(v[2] for v in flow['filings'].values())<=cut
    cols=('2025-02','2025-12','2026-02','2026-03','2026-11') if recent else ('2012-11-30','2013-09-30','2013-11-29','2013-12-31','2014-12-31')
    data=get('new') if recent else get('old')
    omit=set(get('oldpeers'))
    rows=[];skipped={}
    for x in data:
        t=x['ticker']
        if recent and t in omit:continue
        if recent and weighted and not x["shares"] and t!="TEM":x["shares"]=get("weighted").get(t)
        assert x['cik'] not in blocked['forecast' if recent else 'market']
        assert t not in blocked['ticker'] and x['filed']<=cut
        d=q.get(t,{})
        if not all(d.get(k) and d[k][1] for k in cols[3:]):
            skipped[t]='quote'
            continue
        r=dict(x,y=int(cut[:4]),factor=d[cols[4]][1]/d[cols[3]][1])
        if cols[2] in d and cols[0] in d:r['mom']=d[cols[2]][1]/d[cols[0]][1]-1
        if None not in (x['capex'],x['priorCapex']):
            r['cycle']=x['capex']/x['s']-x['priorCapex']/x['priorS']
        signs=[v for v in flow['scores']['2025' if recent else '2013'].get(t,[]) if v is not None]
        if len(signs)>=3:r.update(flow=mean(signs),votes=sum(signs))
        date='2026-02' if recent else '2013-12-19'
        if t in prices and d.get(cols[1]) and d.get(date) and r['shares'] and None not in (r['debt'],r['cash']):
            cap=r['shares']*prices[t]*d[date][0]/d[cols[1]][0]
            ev=cap+r['debt']-r['cash']
            if ev>0:r.update(cap=cap,ev=ev)
        rows.append(r)
    use=[r for r in rows if 'ev'in r]
    train=[x for x in obs if x['cik'] not in exclusions and x['known'] and x['known']<=('2025-09-30' if recent else '2013-09-30')]
    info=forecast(use,train,int(cut[:4]),.055+rate['observations'][-1]['value']/100)
    return rows,skipped,info

blocked=get('exclude')
os.chdir(G)
obs,book=panel()
os.chdir(P)
if __name__=='__main__':
    Path('old.json').write_text(json.dumps(old(),separators=(',',':')))
else:
    exclusions={r['cik'] for r in get('old')+get('new')}
