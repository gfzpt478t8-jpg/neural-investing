"""Reconstruct calendar holding-period gross factors and pre-trade spot prices offline."""
from pathlib import Path
import json
from math import prod

HERE=Path(__file__).resolve().parent
CHARTER='https://www.sec.gov/Archives/edgar/data/1091667/000110465916123665/a16-12083_1sc13da.htm'
ROKU='https://www.sec.gov/Archives/edgar/data/1428439/000119312523122426/d387840dars.pdf'

def calculate(key:str,r:dict)->tuple[dict,dict]:
    y=r.get('yahoo')
    date,start,end=r['date'],r['start'],r['end']
    price=factor=None
    notes=[]
    sources=[]
    checks={}
    if y and all(y['close'].values()) and all(y['adjusted'].values()):
        assert y['currency']=='USD' and y['symbol']==r['ticker']
        sources.append(y['url'])
        def spot(dt):
            return round(y['close'][dt]*prod(n/d for day,(n,d) in y['splits'].items() if day>dt),2)
        price=spot(date)
        factor=y['adjusted'][end]/y['adjusted'][start]
        implied=y['close'][end]/y['close'][start]*prod(1/(1-a/b) for _,a,b,c in y['dividends'])
        checks['implied_adjustment_residual_bp']=round(10000*(factor/implied-1),4)
        for label,dt in [('signal',date),('start',start),('end',end)]:
            if mark:=r['ftd_'+label]:
                checks[label+'_minus_sec_usd']=round(spot(dt)-mark['price'],4)
        if key=='2015-16117M305':
            factor*=0.9042
            sources.append(CHARTER)
            notes.append('Applied 0.9042 new CHTR per old share in May 2016.')
        if any(start<dt<=end and n%d for dt,(n,d) in y['splits'].items()):
            notes.append('Uses provider share adjustment for distributions or splits during holding period.')
    else:
        if f:=r.get('ftd_signal') or r.get('ftd_earlier'):
            price=f['price']
            date=f.get('price_date',date)
            sources.append(f['url'])
            notes.append('SEC FTD prior business day price, settlement '+f['asof']+'.')
            if date<str(r['year'])+'-12-15':
                notes.append('Stale signal price before 15 December.')
        else:
            date=None
        if key in ('2020-77543R102','2022-77543R102'):
            c=r['cmc']
            factor=c['close'][end]/c['close'][start]
            sources.extend([c['url'],ROKU])
            notes.append('ROKU year-end prices, no dividends.')
            if r['ftd_end']:checks['end_minus_sec_usd']=round(c['close'][end]-r['ftd_end']['price'],4)
        else:
            notes.append('Requires separate event or historical evidence.')
    if factor and (x:=r.get('crosscheck')):
        checks['minus_trr_bp']=round(10000*(factor-1-x['annual_pct']/100),4)
    return dict(ticker=r['ticker'],date=date,price=price,start=start,end=end,factor=factor,notes=' '.join(notes),provenance=' | '.join(sources)),checks

if __name__=='__main__':
    rows=json.loads((HERE/'observations.json').read_text())
    panel={}
    audit={}
    for key,r in rows.items():
        panel[key],audit[key]=calculate(key,r)
    for name,data in [('panel',panel),('audit',audit)]:
        path=HERE/(name+'.json')
        path.with_suffix('.tmp').write_text(json.dumps(data,indent=2))
        path.with_suffix('.tmp').replace(path)
    print('Gross factors',sum(r['factor'] is not None for r in panel.values()),'of',len(panel))
    for label in sorted({k for a in audit.values() for k in a}):
        x=[(abs(a[label]),k) for k,a in audit.items() if label in a]
        print(label,len(x),max(x))
