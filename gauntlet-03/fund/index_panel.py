"""Reconstruct the dated DJIA accounting panel from the same SEC source and logic."""
from collections import defaultdict
from pathlib import Path
import json
from fetch import read, cached, batch
from panel import make,empty
from statements import extract
CIK={'AAPL':320193,'AMGN':318154,'AMZN':1018724,'AXP':4962,'BA':12927,'CAT':18230,'CRM':1108524,
     'CSCO':858877,'CVX':93410,'DD':1666700,'DD-old':30554,'DIS':1744489,'DOW':1751788,'GE':40545,
     'GS':886982,'HD':354950,'HON':773840,'IBM':51143,'INTC':50863,'JNJ':200406,'JPM':19617,'KO':21344,
     'MCD':63908,'MMM':66740,'MRK':310158,'MSFT':789019,'NKE':320187,'NVDA':1045810,'PFE':78003,'PG':80424,
     'RTX':101829,'SHW':89800,'T':732717,'TRV':86312,'UNH':731766,'V':1403161,'VZ':732712,'WBA':1618921,
     'WMT':104169,'XOM':34088,'DIS-old':1001039}
# Consolidated balance sheets in 10-Q reports, directly checked when the only SEC
# cash concept included restricted cash. Tuples are cash and current securities.
cash_table={'MMM':dict(enumerate([(2831,586),(3185,338),(7731,30),(4121,440),(4878,855),(3404,185),(5140,73),(6050,1245)],2017)),
            'PG':dict(enumerate([(13392,0),(10370,0),(6710,0),(9733,0),(12156,0)],2020)),
            'INTC':{2022:(4529,18030),2023:(7621,17409)}}
def audit(out):
    for k,v in out.items():
        y=int(k[:4]);s=v['ticker'];meta=v['provenance']
        if not v['sales']:continue
        prev=out.get(f'{y-1}-{s}',{}).get('sales')
        if prev and v['prior_sales'] and abs(v['prior_sales']/prev-1)>.05:
            v['notes'].append('Prior TTM differs by >5% from year-earlier filing vintage. Check reclassification or structural change.')
        if k=='2024-MMM':
            v['notes'].append('Solventum spin-off. Annual sales include discontinued business while YTD comparatives exclude it. Mixed basis.')
        if k in ('2019-DIS','2015-PG','2021-IBM','2017-DD','2018-DD','2019-DOW','2016-GE'):
            v['notes'].append('Transaction or change in reporting perimeter may distort comparison.')
        if s=='CAT' and v['debt'] is None:
            v['notes'].append('Consolidated financial debt unavailable. Captive finance operations have separate borrowings.')
        if y not in cash_table.get(s,{}):continue
        cash,inv=cash_table[s][y]
        f=meta['sales'][1]
        suffix='x10q' if s=='MMM' and y<=2020 else ''
        doc=s.lower()+'-'+v['end'].replace('-','')+suffix+'.htm'
        meta['balance_sheet_url']=f'https://www.sec.gov/Archives/edgar/data/{CIK[s]}/'+f['accn'].replace('-','')+'/'+doc
        meta['cash']=[dict(tag='CashAndEquivalentsBalanceSheet',filed=f['filed'],end=v['end'],accn=f['accn'],form='10-Q',value=cash)]
        if inv:meta['cash'].append(dict(meta['cash'][0],tag='CurrentSecuritiesBalanceSheet',value=inv))
        v['cash']=cash+inv
        if 'No mapped cash figure' in v['notes']:v['notes'].remove('No mapped cash figure')
def run():
    pool=read('../index/composition.json')
    batch({s:{'ticker':s,'cik':c} for s,c in CIK.items()})
    requests=defaultdict(list)
    for yr,names in pool.items():
        assert len(set(names))==30
        for s in names:
            cik=CIK['DIS-old' if s=='DIS' and int(yr)<2019 else s]
            requests[cik].append((int(yr),s))
    out={}
    for cik,jobs in requests.items():
        raw=read(cached(cik))
        assert int(raw['cik'])==cik
        obs=extract(raw)
        for y,s in jobs:
            out[f'{y}-{s}']=make(obs,y,s,cik)
    audit(out)
    print(len(out),'rows')
    for key in ('sales','ebit','prior_sales','shares','future_sales','future3_sales'):
        print(key,sum(m[key]is not None for m in out.values()))
    dest=Path('../index/fund/panel.tmp')
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(dict(sorted(out.items())),indent=1,allow_nan=False))
    dest.replace(dest.with_suffix('.json'))
if __name__=='__main__':run()
