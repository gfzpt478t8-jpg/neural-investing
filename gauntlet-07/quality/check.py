"""Reconcile SEC annual line items against same-accession extracts, plus optional source cache."""
from annual import *
import gzip,sys,re
from math import isclose

def check(raw=False):
    a=read(HERE/'annual.json');u=read(HERE/'issuers.json')
    z=json.loads(gzip.decompress((HERE/'facts.json.gz').read_bytes()))
    assert len({r['accn']for r in a})==len(a)==len({(r['cik'],r['end'])for r in a})==len(z)
    assert set(r['cik']for r in a)==set(u)
    refs={('META','2023-12-31'):(134902,46751,27266),('WMT','2024-01-31'):(648125,27012,20606),
          ('AAPL','2024-09-28'):(391035,123216,9447),('MSFT','2024-06-30'):(245122,109433,44477),
          ('NVDA','2023-01-29'):(26974,4224,1833),('WAT','2023-12-31'):(2956.416,817.676,160.632)}
    special={('GM','2017-12-31'):95290.,('VRSN','2015-12-31'):1869.68,('USG','2017-12-31'):1078.,('DVA','2017-12-31'):9336.231}
    by_cik=defaultdict(list);count=0;extra=0
    for r,(c,t,(filed,accn,start,end),facts) in zip(a,z):
        assert str(c)==r['cik'] and t==r['ticker'] and accn==r['accn'] and (filed,start,end)==(r['filed'],r['start'],r['end'])
        assert 350<=days(start,end)+1<=380 and 0<=days(end,filed)<=180 and filed<='2024-12-20'
        key=(t,end)
        if key in refs:assert tuple(r[k]for k in ('sales','ebit','capex'))==refs.pop(key),key
        if key in special:assert isclose(r['debt'],special.pop(key)),key
        for k,tags in r['tags'].items():
            assert bool(tags)==(r[k] is not None)
            if not tags:continue
            if tags==['SECStatementCashFlow']:
                row=read(HERE/('nvda.json' if t=='NVDA' else 'waters.json'))[accn]
                assert row['filed']==filed and accn.replace('-','')in row['url']
                line=row['line'].split('(')[1].split(')')[0].strip()
                assert int(line.replace(',',''))/(1000 if ','in line and t=='WAT' or t=='NVDA' and end<'2016'else 1)==r[k]
                extra+=1
                continue
            total=0.
            for tag in tags:
                if tag.startswith('-'):total-=r['excise']
                else:total+=facts[tag]*(r.get('share_multiplier',1) if k in ('prior_shares','shares')else 1)
                count+=1
            if k in ('capex','buybacks','dividends'):total=abs(total)
            assert isclose(total,r[k]),(key,k,total,r[k])
        by_cik[r['cik']].append(r)
    assert not refs and not special
    print(len(a),'annual reports,',len(u),'CIKs,',count,'inputs and',extra,'cash-flow statement bridges reconciled')
    if not raw:return
    for c,rr in by_cik.items():
        current=list(process(int(c),u[c]))
        assert current==[x for x in z if str(x[0])==c]
    print('Raw SEC Companyfacts reproduced all condensed inputs')
if __name__=='__main__':check('--raw'in sys.argv)
