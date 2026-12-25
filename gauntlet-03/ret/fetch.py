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
def trr(t):
    url='https://totalrealreturns.com/n/'+t
    s=get(url,CACHE/(t+'.trr'))
    if not s or f'{t} Total Return Stock Chart' not in s:return None
    a=re.findall(r'data-js-href="[^"]+?\?start=(20\d\d-\d\d-\d\d)&amp;end=(20\d\d-\d\d-\d\d)"[^>]*><span[^>]*>([^%]+)%',s)
    try:return dict(url=url,pct={int(e[:4]):float(v.replace('−','-').replace(',','')) for b,e,v in a if '2015'<=e<'2026' and b[:4]==e[:4] or (b[:4]<e[:4] and e[5:7]=='12')})
    except ValueError:return None
def fetch(t):
    y=yahoo(t);v=trr(t)
    print(t,(y or {}).get('name','NO QUOTES'),len((v or {}).get('pct',{})),flush=True)
    return t,(y,v)
def download(ts):
    with concurrent.futures.ThreadPoolExecutor(4) as e:
        return dict(e.map(fetch,sorted(set(ts))))
if __name__=='__main__' and sys.argv[1:]:
    download(sys.argv[1:])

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
        if 'ftd_earlier' not in rec and t=='LBRDK':
            for (dt,c),v in sorted(ftd(str(y)+'12a').items(),reverse=True):
                if c==cu:
                    rec['ftd_earlier']={**v,'price_date':past(y,12,int(dt[-2:])-1)}
                    break
    if t=='ROKU' and y in (2020,2022):
        url='https://companiesmarketcap.com/roku/stock-price-history/'
        page=get(url,CACHE/'roku.cmc')
        raw=json.loads(re.search(r'data = (\[.*?\]);?',page).group(1))
        prices={day(o['d']):round(o['v'],2) for o in raw}
        rec['cmc']={'url':url,'close':{d:prices[d] for d in [start,end]}}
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
def gather():
    symbols=json.loads(Path('../symbols.json').read_text())
    if "11271J107" in symbols:symbols["11271J107"]["ticker"]="BN"
    pool=json.loads(Path('../pool.json').read_text())
    special={'CZR-old','ATVI','AGN-old','HTZ-old','AGN','DOW-old','DVMT','HES','AL','AABA','VRTV'}
    ts={symbols[p['cusip']]['ticker'] for positions in pool.values() for p in positions if p['cusip'] in symbols}|{'SPY'}
    exclude=ts&special
    rows={}
    def work(t):
        ya=None if t in exclude else yahoo(t)
        tr=trr(t) if (CACHE/(t+'.trr')).exists() and t not in exclude else None
        return t,(ya,tr)
    with concurrent.futures.ThreadPoolExecutor(4) as e:
        by_symbol=dict(e.map(work,sorted(ts)))
    for y,positions in sorted(pool.items()):
        for p in positions+[{'cusip':'SPY'}]:
            cu=p['cusip']
            t='SPY' if cu=='SPY' else symbols.get(cu,{}).get('ticker')
            rows[y+'-'+cu]=record(t,cu,int(y),*by_symbol.get(t,(None,None)))
    Path('observations.json.tmp').write_text(json.dumps(rows,indent=2))
    Path('observations.json.tmp').replace('observations.json')
if __name__=='__main__' and not sys.argv[1:]:gather()
