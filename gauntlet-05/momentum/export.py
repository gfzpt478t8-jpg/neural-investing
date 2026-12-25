"""Extract month-end observations from cached market data. Run from source workspace for refresh."""
from pathlib import Path
from datetime import datetime,timezone
from functools import lru_cache
import json,re
base=Path(__file__).resolve().parent
cache=Path('/tmp/momentum05')
prior=Path('/tmp/g03-ret')
cmc=dict(zip('MA META BHC V AAPL EBAY BKNG MU ADBE DG TDG BA CAT CSCO DIS HD INTC JNJ KO MCD MMM MSFT PG RTX T VZ WMT WBA ROKU ATVI'.split(),'mastercard meta-platforms bausch-health visa apple ebay booking-holdings micron-technology adobe dollar-general transdigm boeing caterpillar cisco walt-disney home-depot intel johnson-and-johnson coca-cola mcdonald 3m microsoft procter-and-gamble raytheon-technologies att verizon walmart walgreens-boots-alliance roku activision-blizzard'.split()))
def day(t):return datetime.fromtimestamp(t,timezone.utc).date().isoformat()
@lru_cache(None)
def market(t,source):
 if source=='cmc':
    p={'ROKU':prior/'roku.cmc','ATVI':Path('/tmp/03-activision-blizzard')}.get(t,cache/('cmc-'+cmc[t]))
    raw=json.loads(re.search('data = (\\[.*?\\]);?',p.read_text()).group(1))
    return 'https://companiesmarketcap.com/'+cmc[t]+'/stock-price-history/',{day(x['d']):float(x['v'])for x in raw}
 r=json.loads((prior/(t+'.q2')).read_text())['chart']['result'][0]
 assert r['meta']['currency']=='USD' and r['meta']['symbol']==t
 return f'https://query2.finance.yahoo.com/v8/finance/chart/{t}?period1=1417392000&period2=1798156800&interval=1d&events=div%2Csplits',{day(d):v for d,v in zip(r['timestamp'],r['indicators']['adjclose'][0]['adjclose']) if v}
calendar={d[:7]:d for d in market('SPY','yf')[1]}
calendar.update({'2013-12':'2013-12-31','2014-11':'2014-11-28'})
def series(t,months,src):
 url,d=market(t,src)
 ds=[calendar[m] for m in months]
 return dict(source=url,dates=ds,marks=[d.get(k)for k in ds])
special=json.loads((base/'special.json').read_text())
raw={}
for g in ['primary','dow']:
 d=json.loads((base.parent.parent/'g04'/(g+'.json')).read_text())
 for r in d['rows']+[dict(key=f"{a['year']-1}-SPY",year=a['year'],ticker='SPY',factor=1) for a in d['annual']]:
    key=r['key'];t=r['ticker'];y=r['year']-1
    m=[f'{y-1}-12',f'{y}-11']
    n=[f'{y}-12']+[f'{y+1}-{i:02}'for i in range(1,13)]
    rec=dict(ticker=t,observed=r['factor']if t!='SPY'else None,period=[calendar[i]for i in m],momentum=None,holding=None)
    if t not in ('AGN-old','AGN','CZR-old','DD-old'):
        if y!=2014 or t in cmc:
            rec['momentum']=series(t,m,'cmc' if y==2014 or t in ('ATVI','ROKU','WBA')else 'yf')
        rec['holding']=series(t,n,'cmc' if t in ('ATVI','ROKU','WBA')else 'yf')
    for section in ['momentum','holding']:
        if not rec[section]:continue
        if t=='CHTR' and (y==2015 if section=='holding' else y==2016):
            rec[section].update(splitMonth='2016-05',ratio=.9042,note='Charter May 2016 exchange.',ref='https://www.sec.gov/Archives/edgar/data/1091667/000110465916123665/a16-12083_1sc13da.htm')
        if t=='WBA':rec[section]['note']='CompaniesMarketCap chart with distributions. Annual adjusted return slightly differs from ETFreplay.'
        if t=='ROKU':rec[section]['note']='ROKU, no dividends.'
        if t=='ATVI':
            year=y+int(section=='holding')
            rec[section].update(cash={2017:.30,2018:.34,2019:.37}[year],cashMonth=f'{year}-05',note='ATVI annual distribution in cash, held from May payout date.',ref='https://www.sec.gov/Archives/edgar/data/718877/000071887720000003/atvi-12312019x10xk.htm')
    if key in special:
        rec['momentum']=dict(dates=rec['period'],**special[key])
    raw[key]=rec
(base/'marks.json').write_text(json.dumps(raw,indent=1))
