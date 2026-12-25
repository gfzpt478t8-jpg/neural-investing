"""Cross-check raw manager filings, prices and corporate-action inputs."""
from replay import *
def verify():
 filings=read('holdings');positions=read('positions');counts={'financeapis.dev':0,'FormThirteen':0}
 assert read('sub')['name']=='Fundsmith LLP'
 for y,f in filings.items():
    orig=read('xml'+y);b=agg(orig['rows'])
    assert b==agg(f['rows'])
    g=f['filing']
    assert g['cik']=='0001569205' and g['form']=='13F-HR' and y+'-10-01'<=g['filedDate']<=y+'-12-20'
    assert g['accession'] in orig['url']
    for provider,key,n in [('financeapis.dev','filings','../api/'+y),('FormThirteen','q2Filings','form'+y)]:
        if provider=='FormThirteen' and y=='2016':continue
        d=read(n)
        assert [x['accession']for x in d['provenance'][key]]==[g['accession']]
        data=[[x['cusip'],x['nameOfIssuer'],x['titleOfClass'],x['value'],x['sshPrnamt']]for x in d['holdings'] if x['sshPrnamtType']=='SH' and not x.get('putCall') and x['value']>0 and x['sshPrnamt']>0]
        if agg(data)!=b:print(y,provider,agg(data).keys()-b.keys(),b.keys()-agg(data).keys())
        assert agg(data)==b
        counts[provider]+=len(b)
    rows=[r for r in positions if r['year']==int(y)+1];assert len(rows)==15
    for z,o in zip(rows,sorted(orig['rows'],key=lambda r:(-r[3],r[0]))):
        assert z['reportedCusip']==o[0] and z['name']==o[1]
 print('CUSIP totals:',counts)
 for r in read('id_checks'):
    assert abs(r['mark']/r['implied']-1)<.01
 a=read('audit')
 for k in sorted({k for d in a.values() for k in d}):
    m=[abs(d[k])for d in a.values()if k in d]
    print(k,len(m),max(m))
    assert max(m)<=(1. if 'bp' in k else .01)
 assert sum(r.get('cashOnly',False)for r in positions)==1
 assert sum(r['stale']for r in positions)==1
 assert all(r['factor']>0 for r in positions)
 print('165 Fundsmith holding observations verified')
if __name__=='__main__':verify()
