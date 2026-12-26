"""Reconcile financeapis.dev get_13f_holdings(raw,topN=500) with FormThirteen."""
from localdata import read,save,cache
from collections import Counter,defaultdict

def compare(data):
    counts=defaultdict(Counter)
    skipped=[]
    for k,item in data.items():
        y=int(k[:4])+1
        a,b=Counter(),Counter()
        for u,n in item['finance']:a[u.upper().strip()]+=n
        for u,n in item['form']:b[u.upper().strip()]+=n
        f=item['filings']
        if not (a==b and f==item['provenance'] and len(f)==1 and f[0]['filedDate']<=f'{y}-03-31'):
            skipped.append(k)
            continue
        counts[y].update(u for u in a if a[u]>0)
    return counts,skipped

if __name__=='__main__':
    data={}
    for path in sorted(cache.glob('*.fin')):
        k=path.stem
        y,c=k.split('-')
        a=read(path)
        b=read(path.with_suffix('.form'))
        data[k]=dict(filings=a['filings'],provenance=b['provenance']['q2Filings'],
            url=f'https://formthirteen.com/api/v1/edgar/forms/13f/holdings/{c}/{y}-Q3/{y}-Q4',
            finance=[r[:2]for r in a['rows']],
            form=[[r['cusip'],r['sshPrnamt']]for r in b['holdings'] if not r['putCall'] and r['sshPrnamtType']=='SH'])
    votes,skip=compare(data)
    print(len(data),sum(c.total() for c in votes.values()),skip)
    save('providers.json.gz',data)
