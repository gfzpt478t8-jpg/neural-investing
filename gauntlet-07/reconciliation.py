from score import *
from collections import Counter
import math
def main():
    raw=read('quality/annual');book={(r['cik'],r['end']):r for r in raw}
    counts=Counter();conflicts=[];matches=[]
    for f in sorted(Path('api').glob('*_*.json')):
        z=json.loads(f.read_text());name=z['metric'];field='sales' if name=='revenue'else 'capex'
        for end,r in z['series']:
            if not r or r.get('unit')!='USD' or r.get('value')==None:continue
            k=z['cik'],end
            if k not in book:continue
            ref=book[k]
            if r['filingId']!=ref['accn']or r['filedDate']!=ref['filed']or ref[field] is None:continue
            x=r['value']/1.e6
            if name=='capex':x=abs(x)
            obs=[name,ref['ticker'],end,ref['accn'],ref[field],x,ref['tags'][field],r['components'][0]['concept']]
            if math.isclose(x,ref[field],rel_tol=1.e-6,abs_tol=1.e-5):counts[name]+=1;matches.append(obs)
            else:conflicts.append(obs)
    save('api_matches',dict(counts=counts,matches=matches,conflicts=conflicts))
    print(counts,len(conflicts),Counter((r[0],r[1]) for r in conflicts))
if __name__=='__main__':main()
