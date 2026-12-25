"""Reproduce the Berkshire panel from the original filings and archived price observations."""
from datetime import date,timedelta
from pathlib import Path
import json
from calc import calculate
base=Path(__file__).parent
def read(n):return json.loads((base/(n+'.json')).read_text())
def save(n,d):(base/(n+'.json')).write_text(json.dumps(d,indent=1,allow_nan=False))
def weekday(day):
 while day.weekday()>4:day-=timedelta(days=1)
 return day.isoformat()
def before(day):return weekday(date.fromisoformat(day)-timedelta(days=1))
fo=read('holdings');ids=read('ids');ftd=read('event_ftd');ss=read('ss');q=read('quotes');other=read('other')
def special(t,c,y):
 s=[]
 def mark(c,yr):
    jan={2014:'20150102',2015:'20160104',2016:'20170103',2017:'20180102',2018:'20190102',2019:'20200102',2020:'20210104',2021:'20220103',2022:'20230103',2023:'20240102',2024:'20250102'}[yr]
    if v:=ftd.get(c,{}).get(jan):s.append(v['url']);return v['price']
    value,shares,url=ss[str(yr)][c]
    s.append(url);return round(value*(1000 if yr<2022 else 1)/shares,2)
 signal=weekday(date(y,12,20))
 obs=max(k for k in ftd[c]if k.startswith(str(y)+'12')and before(k)<=signal)
 spot=ftd[c][obs]['price'];s.append(ftd[c][obs]['url'])
 start=mark(c,y);exit_cash=div=0.;note=''
 if t=='DTV':
    exit_cash=28.50+1.892*mark('00206R102',2015);div=1.892*.47
    note='July merger, 1.892 AT&T shares and $28.50 per original share, one subsequent dividend.'
    s+=['https://investors.att.com/stockholder-services/cost-basis-guide/worksheet/directv','https://investors.att.com/stock-information/historical-stock-information/historical-common-dividends']
 elif t=='USG'and y==2018:
    exit_cash=43.50;s+=['https://www.sec.gov/Archives/edgar/data/757011/000075701119000030/form8-k_04242019.htm']
 elif t=='PCP'and y==2015:
    exit_cash=235;s+=['https://www.sec.gov/Archives/edgar/data/79958/000007995816000125/pcp12920168-k.htm']
 elif t=='MON':
    exit_cash=128;div=2*.54;s+=['https://www.bayer.com/media/en-us/bayer-closes-monsanto-acquisition/','https://www.sec.gov/Archives/edgar/data/1110783/000111078318000050/mon-20180228xq2.htm']
 elif t=='ATVI':
    exit_cash=95;div=.99;s+=['https://www.sec.gov/Archives/edgar/data/718877/000110465922005154/tm223212d3_8k.htm','https://www.sec.gov/Archives/edgar/data/718877/000162828023025102/atvi63023ex991prtables.htm']
 elif t=='LSXMK'and y==2019:
    exit_cash=mark(c,2020);right=ftd['531229128']['20200520'];div=.0939*right['price']
    note='Sold 0.0939 transferable rights per share at first observed close, 19 May 2020.'
    s+=['https://www.sec.gov/Archives/edgar/data/1560385/000104746920003064/a2241625zs-3asr.htm',right['url']]
 elif t=='LSXMK'and y==2022:
    exit_cash=mark('531229789',2023)+.25*other['LLYVK']['close'];note='Includes 0.25 Liberty Live C share.'
    s+=['https://www.libertyliveholdings.com/investors/news-events/press-releases/detail/10/liberty-media-corporation-completes-reclassification-of-tracking-stocks',other['LLYVK']['url']]
 elif t=='LSXMK'and y==2023:
    v=other['SIRI'];exit_cash=.8375*v['close'];div=.8375*sum(v['dividends'].values());note='Includes 0.8375 new Sirius XM shares and November cash dividend.'
    s+=['https://www.libertymedia.com/investors/news-events/press-releases/detail/542/liberty-media-and-sirius-xm-announce-final-exchange-ratio',v['url']]
 else:
    exit_cash=mark(c,y+1)
    div={('STOR',2020):.36*2+.385*2,('STOR',2021):.385*2+.41,('CBI',2014):.28,('VIAB',2014):.33+.40*3,('PCP',2014):.12,('USG',2017):.50,('PARA',2022):.24+.05*3,('PARA',2023):.20}.get((t,y),0.)
    s.append('https://data.sec.gov/api/xbrl/companyfacts/CIK'+ids[c]['cik'].zfill(10)+'.json')
    if t=='STOR':s+=['https://www.sec.gov/Archives/edgar/data/1538990/000155837021012406/stor-20210913xex99d1.htm','https://www.sec.gov/Archives/edgar/data/1538990/000155837022016332/stor-20220930x10q.htm']
    if t=='PARA':s+=['https://ir.paramount.com/static-files/421c8cdf-e16d-48f0-9603-c62eabc7e1ae#page=68']
 return dict(spot=spot,date=before(obs),factor=(exit_cash+div)/start,entry=start,exit=exit_cash,dividend=div,method='SEC FTD prior close, year-end marks from SEC FTD or implied State Street 13F. Cash held at zero yield. '+note,sources=s)
def run():
 a=[];checks={}
 for sy,h in fo.items():
    y=int(sy);f=h['filing']
    assert f['form']=='13F-HR'and sy+'-10-01'<=f['filedDate']<=sy+'-12-20'
    pool=sorted(h['rows'],key=lambda r:(-r[3],r[0]))[:25]
    assert len(set(r[0]for r in pool))==25
    for j,(c,name,kind,v,n)in enumerate(pool):
        z=ids[c];t=z['ticker'];k=f'{y}-{c}'
        if k in q:
            price,checks[k]=calculate(k,q[k])
            obs=dict(date=price['date'],spot=price['price'],factor=price['factor'],method='Adjusted closes. '+price['notes'],sources=price['provenance'].split(' | '))
        else:obs=special(t,c,y)
        assert obs['factor']>0 and obs['spot']>0 and obs['date']<=sy+'-12-20'
        a.append(dict(year=y+1,cusip=c,**z,**obs,rank=j+1,issuer=name,accession=f['accession'],stale=obs['date']!=weekday(date(y,12,20))))
 assert len(a)==250
 save('positions',a);save('audit',checks)
 print(len(a),'returns,',len(q),'adjusted closes.',sum(r['stale']for r in a),'earlier prices')
if __name__=='__main__':run()
