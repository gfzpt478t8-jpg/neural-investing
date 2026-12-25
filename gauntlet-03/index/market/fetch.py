"""Refresh compact market observations. The offline return calculation is in returns.py."""
from datetime import datetime, timezone, date, timedelta
from pathlib import Path
import math,json,subprocess,concurrent.futures,os,time,zipfile,re,functools,sys
os.chdir(Path(__file__).parent)
CACHE=Path('/tmp/g03-ret')
CACHE.mkdir(exist_ok=True)
def day(t):return datetime.fromtimestamp(t,timezone.utc).date().isoformat()
def past(y,month,dd):
    d=date(y,month,dd)
    while d.weekday()>4:d-=timedelta(days=1)
    return d.isoformat()
def get(url,p):
    if not p.exists() or not p.stat().st_size:
        time.sleep(.2)
        r=subprocess.run(['curl','-fsSL','--max-time','30','-A','Mozilla/5.0',url,'-o',str(p)],stderr=subprocess.DEVNULL)
        if r.returncode:return None
    return p.read_text(errors='ignore')
def yahoo(t):
    for suffix in ['2','1']:
        url=f'https://query{suffix}.finance.yahoo.com/v8/finance/chart/{t}?period1=1417392000&period2=1798156800&interval=1d&events=div%2Csplits'
        try:
            s=get(url,CACHE/(t+'.q'+suffix))
            if not s:continue
            r=json.loads(s)['chart']['result'][0]
            m=r['meta']
            if m['currency']!='USD':continue
            if m['symbol'].upper()!=t.upper():continue
            ds=[day(v) for v in r['timestamp']]
            closes=dict(zip(ds,r['indicators']['quote'][0]['close']))
            adj=dict(zip(ds,r['indicators']['adjclose'][0]['adjclose']))
            splits={day(x['date']):[x['numerator'],x['denominator']] for x in r.get('events',{}).get('splits',{}).values()}
            divs={day(x['date']):x['amount'] for x in r.get('events',{}).get('dividends',{}).values()}
            return dict(url=url,name=m.get('longName') or m.get('shortName'),currency=m['currency'],symbol=m['symbol'],splits=splits,divs=divs,closes=closes,adj=adj)
        except (ValueError,TypeError,KeyError):continue
    return None
def download(ts):
    def item(t):
        ya=yahoo(t)
        if ya:print(t,ya['name'],min(ya['closes']),max(ya['closes']),ya['splits'],flush=True)
        else:print(t,'missing',flush=True)
        return t,ya
    with concurrent.futures.ThreadPoolExecutor(4) as e:
        return dict(e.map(item,sorted(set(ts))))
if __name__=='__main__' and sys.argv[1:]:
    download(sys.argv[1:])

def trr(t):
    url='https://totalrealreturns.com/n/'+t
    s=get(url,CACHE/(t+'.trr'))
    if not s or f'{t} Total Return Stock Chart' not in s:return None
    a=re.findall(r'data-js-href="[^"]+?\?start=(20\d\d-\d\d-\d\d)&amp;end=(20\d\d-\d\d-\d\d)"[^>]*><span[^>]*>([^%]+)%',s)
    try:return dict(url=url,pct={int(e[:4]):float(v.replace('−','-').replace(',','')) for b,e,v in a if '2015'<=e<'2026' and b[:4]==e[:4] or (b[:4]<e[:4] and e[5:7]=='12')})
    except ValueError:return None
@functools.lru_cache(maxsize=3)
def ftd(quarter):
    archive=CACHE/(quarter+'.zip')
    if not archive.exists():
        host='frequently-requested-foia-document-fails-deliver-data' if quarter<'201712b' else 'fails-deliver-data'
        url='https://www.sec.gov/files/data/'+host+'/cnsfails'+quarter+'.zip'
        if subprocess.run(['curl','-fsSL','--max-time','25',url,'-o',str(archive)]).returncode:return {}
        (CACHE/(quarter+'.url')).write_text(url)
    url=(CACHE/(quarter+'.url')).read_text().strip()
    z=zipfile.ZipFile(archive)
    out={}
    for line in z.read(z.namelist()[0]).decode('latin1').splitlines()[1:]:
        cells=line.split('|')
        if len(cells)!=6: continue
        d,c,t,qty,n,price=cells
        try:p=float(price)
        except ValueError:continue
        if p>0:out[d,c]={'asof':d,'cusip':c,'ticker':t,'price':p,'url':url}
    return out

def record(t,cu,y,yahoo,tr):
    signal=past(y,12,20)
    start=past(y,12,31);end=past(y+1,12,31)
    nextday=date.fromisoformat(signal)+timedelta(days=1)
    while nextday.weekday()>4:nextday+=timedelta(days=1)
    rec={'ticker':t,'cusip':cu,'year':y,'date':signal,'start':start,'end':end}
    q=str(y)+'12b'
    rec['ftd_signal']=ftd(q).get((nextday.strftime('%Y%m%d'),cu))
    if rec['ftd_signal'] is None and (not yahoo or not yahoo['closes'].get(signal)):
        for (dt,c),v in sorted(ftd(q).items(),reverse=True):
            if c==cu and dt<nextday.strftime('%Y%m%d'):
                rec['ftd_earlier']={**v,'price_date':past(y,12,int(dt[-2:])-1)}
                break
    def mark(y):
        zz=ftd(str(y+1)+'01a')
        return zz.get((min(k for k,c in zz),cu)) if zz else None
    rec['ftd_start']=mark(y)
    rec['ftd_end']=mark(y+1)
    if yahoo:
        yq=yahoo
        c=yq['closes'];a=yq['adj']
        divs=[]
        for d,amount in yq['divs'].items():
            if start<d<=end:
                prior=max(dd for dd,cv in c.items() if dd<d and cv)
                divs.append([d,amount,c[prior],c.get(d)])
        if c.get(signal) and not a.get(start):print('incomplete',t,y,flush=True)
        rec['yahoo']=dict(url=yq['url'],symbol=yq['symbol'],name=yq['name'],currency=yq['currency'],
            splits={d:ratio for d,ratio in yq['splits'].items() if d>signal},dividends=divs,
            close={d:c.get(d) for d in (signal,start,end)},adjusted={d:a.get(d) for d in (start,end)})
    if tr and y+1 in tr['pct']:
        rec['crosscheck']=dict(url=tr['url'],annual_pct=tr['pct'][y+1])
    return rec

# ETFreplay archived annual total returns, in percent. WBA left the index in 2024.
WBA={2019:-11.02,2020:-29.33,2021:35.81,2022:-25.00,2023:-25.07,2024:-61.39}
EVENT_CHECKS={'2018-DD':-13.96,'2019-RTX':-21.95,'2019-PFE':3.21,'2020-IBM':17.00,
              '2020-MRK':1.86,'2023-MMM':46.10,'2024-HON':-6.34}
def append_event_checks(rows):
    for k,v in EVENT_CHECKS.items():
        url='https://www.etfreplay.com/etf/'+k[5:].lower()
        if k=='2019-RTX':url='https://www.financecharts.com/stocks/RTX/all-metrics'
        rows[k]['event_check']={'url':url,'annual_pct':v}
def gather():
    pool=json.loads(Path('../composition.json').read_text())
    ts={s for names in pool.values() for s in names}|{'SPY','DIA'}
    by_symbol=download(ts-{'DD-old','WBA'})
    rows={}
    for y,positions in sorted(pool.items()):
        assert len(set(positions))==len(positions)==30
        q=ftd(y+'12b')
        for t in positions+['SPY','DIA']:
            if t=='DD-old':continue
            traded={'RTX':'UTX','DD':'DWDP'}.get(t,t)
            observed=set(c for (_,c),v in q.items() if v['ticker']==traded)
            cu=next(iter(observed)) if len(observed)==1 else None
            if t=='WBA':cu='931427108'
            tr=trr(t) if (CACHE/(t+'.trr')).exists() else None
            rec=record(t,cu,int(y),by_symbol.get(t),tr)
            if t=='WBA':
                rec['archived_total_return']={'url':'https://www.etfreplay.com/etf/wba','annual_pct':WBA[int(y)+1]}
            rec['formation_ticker']=traded
            rows[y+'-'+t]=rec
    append_event_checks(rows)
    Path('observations.json.tmp').write_text(json.dumps(rows,indent=2))
    Path('observations.json.tmp').replace('observations.json')
if __name__=='__main__' and not sys.argv[1:]:gather()
