"""Reproduce the accounting panel from public SEC issuer records; no market data."""
from fetch import read,cached,url,batch
from statements import extract,flow,number,balance,days,shift,SALES,PARTIAL,EBIT
from collections import defaultdict
from pathlib import Path
import json
MULTI=set('META FB GOOGL GOOG MA V NKE DASH CRWD CSGP WDAY SNOW STZ BKNG'.split())-{'BKNG','CSGP'}
def empty():
    return dict.fromkeys('sales ebit prior_sales cash debt minority shares end filed shares_basis future_sales future_ebit future_end future3_sales future3_ebit future3_end'.split())
def nearest(rows,end,years):
    approx=shift(end,365*years)
    candidates=sorted({r['end'] for r in rows if r['tag'] in SALES+PARTIAL and abs(days(approx,r['end']))<=14},key=lambda e:(abs(days(approx,e)),e))
    for e in candidates:
        a=flow(rows,SALES,e)
        if a:return e,a
    return None,[]
def make(obs,y,s,cik):
    notes=[];source={'url':url(cik)}
    result=dict(empty(),ticker=s,cik=str(cik),notes=notes,provenance=source)
    cut=f'{y}-12-20'
    rows=[r for r in obs if r['filed']<=cut and r['end']>=f'{y-4}-01-01']
    possible=sorted({r['end']for r in rows if r['tag'] in SALES+PARTIAL and f'{y}-05-01'<=r['end']<=f'{y}-11-30'},reverse=True)
    for end in possible:
        sales=flow(rows,SALES,end)
        if sales and number(sales)>0:break
    else:
        notes.append('No eligible trailing sales');return result
    ebit=flow(rows,EBIT,end)
    if possible[0]!=end:notes.append('Later report lacks a complete TTM')
    if not ebit:notes.append('Missing operating income')
    prev_end,prev=nearest(rows,end,-1)
    if not prev:notes.append('Missing prior TTM')
    if prev and number(prev)<=0:notes.append('Prior TTM nonpositive')
    if s in MULTI:notes.append('Issuer may have multiple share classes')
    b,meta=balance(rows,end,notes)
    if (int(cik),y) in ((1110803,2019),(313616,2023),(313616,2024)):
        # Checked line items in the consolidated balance sheets, disambiguating restricted-cash XBRL labels.
        amount,suffix={2019:(1815,'form10-qfy19q3'),2023:(12277,'dhr-20230929'),2024:(2627,'dhr-20240927')}[y]
        f=sales[1]
        source['balance_sheet_url']=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/'+f['accn'].replace('-','')+'/'+suffix+'.htm'
        meta['cash']=[dict(tag='CashAndEquivalentsBalanceSheet',filed=f['filed'],end=end,accn=f['accn'],form='10-Q',value=amount)]
        if y==2019:meta['cash'].append(dict(meta['cash'][0],tag='ShortTermInvestments',value=1351))
        b['cash']=sum(r['value'] for r in meta['cash'])
        if 'No mapped cash figure' in notes:notes.remove('No mapped cash figure')
    if int(cik)==16918 and y in (2016,2017):
        f=sales[1]
        source['cover_url']='https://www.sec.gov/Archives/edgar/data/16918/'+f['accn'].replace('-','')+f'/stz831{y}10q.htm'
        amounts=(177722867,23352727,2000) if y==2016 else (172270807,23334227,3720)
        meta['shares']=[dict(tag='STZClass'+k+'Shares',filed=f['filed'],end=f'{y}-09-30',
            accn=f['accn'],form='10-Q',value=v/1e6)for k,v in zip('AB1',amounts)]
        b['shares']=sum(r['value'] for r in meta['shares'])
        if 'No mapped share count' in notes:notes.remove('No mapped share count')
    if int(cik)==1403161 and 2014<=y<=2024:
        # Visa 10-K Stockholders' Equity table, "As-converted Class A Common Stock", total millions.
        counts=[618,2434,2422,2350,2291,2237,2197,2161,2103,2047,1983]
        f=sales[0]
        suffix={2014:'v09301410-k',2019:'v093019form10k'}.get(y,f'v0930{y%100}' if y<2019 else f'v-{y}0930')
        source['equity_url']='https://www.sec.gov/Archives/edgar/data/1403161/'+f['accn'].replace('-','')+'/'+suffix+'.htm'
        meta['shares']=[dict(tag='AsConvertedClassACommonStock',filed=f['filed'],end=end,
            accn=f['accn'],form='10-K',value=counts[y-2014])]
        b['shares']=counts[y-2014]
        if 'No mapped share count' in notes:notes.remove('No mapped share count')
        notes.append('10-K as-converted Class A total, rounded to millions')
    if int(cik)==1288776 and y==2015:
        notes.remove('No mapped share count')
        source['cover_url']='https://www.sec.gov/Archives/edgar/data/1288776/000128877615000046/goog10-qq32015.htm'
        meta['shares']=[dict(tag='AlphabetClass'+k+'Shares',filed='2015-10-29',end='2015-10-22',
            accn='0001288776-15-000046',form='10-Q',value=v/1e6)
            for k,v in zip('ABC',(291327781,50893362,345504021))]
        b['shares']=sum(r['value'] for r in meta['shares'])
    share=meta['shares'][0]['tag'] if meta['shares'] else None
    if len(meta['shares'])>1:share='Combined cover shares'
    if len({r['tag'] for r in sales})>1:notes.append('Revenue tag change across TTM')
    if 'DebtCurrent' not in [r['tag']for r in meta['debt']] and any('Noncurrent' in r['tag']for r in meta['debt']) and len(meta['debt'])==1:notes.append('Noncurrent debt only')
    if any(v['form'].endswith('/A') for v in sales+ebit+prev):notes.append('Amendment known by cutoff')
    source.update(meta,sales=sales,ebit=ebit,prior_sales=prev)
    fields=['sales','ebit','prior_sales','cash','debt','minority','shares']
    filed=max(r['filed']for k in fields for r in source[k])
    assert filed<=cut
    result.update(b,end=end,filed=filed,shares_basis=share,prior_end=prev_end,
        sales=number(sales),ebit=number(ebit),prior_sales=number(prev))
    successor={1288776:1652044,1001039:1744489}.get(int(cik))
    original=obs
    if successor and cached(successor).exists():
        obs=extract(read(cached(successor)))
        source['successor_url']=url(successor)
        notes.append('Forward filings use successor CIK')
    for h,key in ((1,'future'),(3,'future3')):
        if y+h>2025:continue
        forward_obs=original if int(cik)==1001039 and y+h<=2018 else obs
        then=[r for r in forward_obs if r['filed']<=f'{y+h+1}-04-01' and r['end']>=f'{y+h-2}-01-01']
        d,f=nearest(then,end,h)
        if not f:continue
        result[key+'_end']=d
        for metric,vals in [('sales',f),('ebit',flow(then,EBIT,d))]:
            result[key+'_'+metric]=number(vals)
            source[key+'_'+metric]=vals
    return result
def run(refresh=True):
    symbols=read('../symbols.json');pool=read('../pool.json')
    if '039653100' in symbols:symbols['039653100']['cik']=1739445
    if refresh:batch({**symbols, 'DIS-old': {'ticker':'DIS-old','cik':1001039}})
    requests=defaultdict(list);out={}
    for y,ls in pool.items():
        for r in ls:
            cu=r['cusip'];s=symbols.get(cu,{})
            requests[1001039 if s.get('ticker')=='DIS' and y=='2018' else s.get('cik')].append((y,cu,s.get('ticker')))
    for cik,jobs in requests.items():
        if not cik or not cached(cik).exists():
            for y,cu,s in jobs:out[y+'-'+cu]=dict(empty(),ticker=s,cik=cik,notes=['No mapped CIK or SEC Companyfacts response'],provenance={})
            continue
        raw=read(cached(cik))
        assert int(cik)==int(raw['cik'])
        obs=extract(raw)
        for y,cu,s in jobs:out[y+'-'+cu]=make(obs,int(y),s,cik)
    print(len(out),'rows')
    for key in ('sales','ebit','prior_sales','shares','future_sales','future3_sales'):print(key,sum(m[key]is not None for m in out.values()))
    dest=Path('panel.tmp')
    dest.write_text(json.dumps(dict(sorted(out.items())),indent=1,allow_nan=False))
    dest.replace('panel.json')
if __name__=='__main__':run()
