from prepare import *
from xml.etree import ElementTree
def reconcile():
    def get(row,n):return row.findtext('.//{*}'+n)
    raw=ElementTree.parse('sec_2021q3.xml').getroot()
    rows=read('altimeter')['holdings']
    keys=['cusip','nameOfIssuer','value','sshPrnamt','titleOfClass']
    assert len(raw)==len(rows)==31
    assert sorted([get(r,k) for k in keys] for r in raw)==sorted([str(r[k]) for k in keys] for r in rows)
    calculated=read('panel')
    check={}
    for s,x in calculated.items():
        if s=='META':continue
        qr=read('api/'+s+'-quarterly')
        assert int(qr['cik'])==read('ids')[s]
        r=next(v for v in qr['rows'] if v['end']==x['period'])
        assert r['filedDate']<=x['date']
        assert r['filingId'].replace('-','') in x['url']
        assert any(z['value']==r['value']/1e6 and z['accn']==r['filingId'] and z['start']==r['start'] and z['end']==r['end'] for z in read('edgar')[s]['sales'])
        check[s]=r['filingId']
    assert len(check)==20
    save('sources',dict(holdings_url='https://www.sec.gov/Archives/edgar/data/1541617/000154161721000009/altcap13f3q21infotable.xml',
        number_matched=len(rows),columns=keys,financeapis_quarters=check,exceptions={'META':'FinanceAPIs SEC upstream errors. Direct SEC facts used.'},
        method='Normalized financeapis.dev 13F rows verified against SEC table. First-reported quarterly sales verified against dated Companyfacts. TTM uses fiscal year + YTD - prior YTD. Direct SEC facts and pre-listing prospectuses fill gaps. Dates describe when known, not necessarily earliest release.'))
if __name__=='__main__':reconcile()
