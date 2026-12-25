"""Reproduce the 11 September Fundsmith cohorts without selecting on outcome coverage."""
from pathlib import Path
import json
from calc import calculate
base=Path(__file__).resolve().parent
def read(n):return json.loads((base/(n+'.json')).read_text())
def save(n,d):(base/(n+'.json')).write_text(json.dumps(d,indent=1,allow_nan=False))
def agg(rows):
 z={}
 for cu,name,title,v,n in rows:
    a=z.setdefault(cu,[0,0]);a[0]+=v;a[1]+=n
 return z
def portfolio():
 ids=read('ids')
 for y in range(2014,2025):
    q=read(f'xml{y}')
    for rank,row in enumerate(q['rows'][:15],1):
        orig=row[0]
        c={'580135101':'594918104','826552101':'067383109'}.get(orig,orig.zfill(9))
        if 'PAYPAL'in row[1]:c='70450Y103'
        yield dict(year=y+1,cusip=c,reportedCusip=orig,rank=rank,name=row[1],**ids[c])
def run():
 quotes=read('quotes');ss=read('ss');fo=read('holdings');audit={};rows=[]
 for z in portfolio():
    year=z['year']-1;c=z['cusip'];t=z['ticker'];key=f'{year}-{c}'
    d=quotes[key];v,a=calculate(key,d);audit[key]=a
    sources=[read('xml'+str(year))['url'],v['provenance']]
    note=v['notes']
    def mark(y,c):
        usd,n,src=ss[str(y)][c];sources.append(src)
        return round(usd*1000/n,2)
    if t=='BCR':
        url='https://www.sec.gov/Archives/edgar/data/10795/000001079518000018/bdx0331201810-q.htm'
        sources.extend([url,'https://dividendhistory.org/payout/BCR/'])
        if year==2017:
            v['factor']=1.;note+=' Merger closed on Dec 29 before entry. Cash-only benchmark placeholder.';z['cashOnly']=True
        else:
            start=mark(year,c);dist={2014:.94,2015:1.02,2016:1.04}[year]
            end=mark(year+1,c)if year<2016 else 222.93+.5077*mark(2017,'075887109')
            v['factor']=(end+dist)/start;z.update(entry=start,exit=end,dividend=dist)
            note+=' State Street 13F year-end marks. Cash dividends held without interest.'
            if year==2016:note+=' Each share received $222.93 cash and 0.5077 BDX.'
    if t=='DPS':
        start=d['ftd_start']['price'];sources += [d['ftd_start']['url'],'https://data.sec.gov/api/xbrl/companyfacts/CIK0001418135.json']
        dist={2014:1.92,2015:2.12,2016:2.32,2017:.58+103.75+.15}[year]
        if year==2017:
            end=mark(2018,'49271V100')
            note+=' DPS became KDP with $103.75 special dividend and one continuing share. Ordinary dividends $0.58 plus $0.15.'
            sources+=['https://investors.keurigdrpepper.com/2018-06-26-Dr-Pepper-Snapple-Group-Sets-Record-Date-for-Special-Dividend-Contemplated-by-Keurig-Transaction-and-Provides-Estimated-Earnings-and-Profits','https://www.keurigdrpepper.com/keurig-dr-pepper-declares-first-quarterly-dividend/','https://www.sec.gov/Archives/edgar/data/1418135/000141813518000025/0001418135-18-000025-index.htm']
        else:
            end=d['ftd_end']['price'];sources.append(d['ftd_end']['url'])
        v['factor']=(end+dist)/start;z.update(entry=start,exit=end,dividend=dist)
        note+=' Cash dividends held without interest.'
    assert v['factor']>0 and v['price']>0 and v['date']<=f'{year}-12-20'
    rows.append(z|dict(spot=v['price'],date=v['date'],factor=v['factor'],stale=v['date']!=d['date'],sources=sources,notes=note,accession=fo[str(year)]['filing']['accession']))
 assert len(rows)==len(set((r['year'],r['cik'])for r in rows))==165
 save('audit',audit);save('positions',rows)
if __name__=='__main__':run()
