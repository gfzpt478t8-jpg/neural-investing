"""Reconcile financeapis.dev get_13f_holdings(raw, topN=500) to FormThirteen."""
from collections import Counter
from exclusions import read,save,P
URL='https://formthirteen.com/api/v1/edgar/forms/13f/holdings/{}/2013-Q2/2013-Q3'
def pair(data):
    votes=Counter()
    for c,r in data.items():
        assert r['filings']==r['form']==[r['form'][0]]
        assert r['filings'][0]['filedDate']<='2013-08-29'
        a,b=Counter(),Counter()
        for k,n,v in r['rows']:a[k.upper()]+=n
        for k,n,d in r['changes']:b[k.upper()]+=n-d
        assert a==b,(c,len(a-b),len(b-a))
        votes.update(k for k in a if a[k]>0)
    return votes

if __name__=='__main__':
    data={f.stem:read(str(f)) for f in sorted(P.parent.glob('cache16/*.fin'))
          if f.with_name(f.stem+'-2013-Q3.json').exists()}
    for c,r in data.items():
        f=read('../cache16/'+c+'-2013-Q3.json')
        r.update(url=URL.format(c),form=f['provenance']['q1Filings'],
                 changes=[[h['cusip'],h['sshPrnamt'],h['deltaShares']] for h in f['holdings'] if h['sshPrnamtType']=='SH' and not h['putCall']])
    v=pair(data)
    print(len(v),v.total())
    save('providers.json.gz',data)
