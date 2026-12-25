"""Audit original 10-K accession identity, dates, scale and mapped arithmetic."""
from annual import HERE,CACHE,read,days
from collections import defaultdict, Counter
from math import isclose

def check(raw=False):
    a=read(HERE/'annual.json')
    assert len({r['accn']for r in a})==len(a)==len({(r['cik'],r['end'])for r in a})
    refs={('META','2023-12-31'):(134902,46751,27266),('WMT','2024-01-31'):(648125,27012,20606),
          ('AAPL','2024-09-28'):(391035,123216,9447),('MSFT','2024-06-30'):(245122,109433,44477)}
    by_cik=defaultdict(list)
    for r in a:
        assert 350<=days(r['start'],r['end'])+1<=380
        assert 0<=days(r['end'],r['filed'])<=180
        if key:=(r['ticker'],r['end']):
            if key in refs:assert tuple(r[k]for k in ('sales','ebit','capex'))==refs.pop(key)
        for k,tags in r['tags'].items():
            assert bool(tags)==(r[k] is not None)
        assert not r['shares'] or 1<=r['shares']<=50000
        by_cik[r['cik']].append(r)
    assert not refs
    print(len(a),'annual reports,',len(by_cik),'CIKs and 4 reference checks passed')
    if not raw:return
    count=0
    for cik,records in by_cik.items():
        data=read(CACHE/cik)['facts']['us-gaap']
        for r in records:
            for k,keys in r['tags'].items():
                if not keys:continue
                total=0
                for name in keys:
                    if name.startswith('-'):
                        total-=r['excise']
                        continue
                    u='shares'if k in ('prior_shares','shares')else 'USD'
                    facts=data[name.removeprefix('prev_')]['units'][u]
                    vals={v['val']/1e6 for v in facts if v['form']=='10-K' and v['filed']==r['filed'] and v['accn']==r['accn']
                          and (days(v['end'],r['start'])==1 and 350<=days(v['start'],v['end'])+1<=380 if k=='prior_shares'
                               else v['end']==r['end'] and v.get('start',r['start'])==r['start'])}
                    assert len(vals)==1,(cik,r['end'],name,vals)
                    total+=vals.pop()*(r.get('share_multiplier',1) if u=='shares' else 1)
                    count+=1
                if k in ('capex','buybacks','dividends'):total=abs(total)
                assert isclose(total,r[k]),(r['ticker'],r['end'],k,total,r[k])
    print(count,'XBRL inputs matched')
if __name__=='__main__':
    import sys
    check('--raw' in sys.argv)
