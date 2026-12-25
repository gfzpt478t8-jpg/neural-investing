"""Recompute pre-fee event returns from the archived evidence. USD, fractional legacy shares."""
from pathlib import Path
import json
BASE=Path(__file__).parent
def run():
    data=json.loads((BASE/'events.json').read_text())
    out={}
    for s,record in data.items():
        p=record['entry']
        q=record['end2022']
        for field,px,unit in [('mark2021',p,1000),('mark2022',q,1)]:
            v,n=record[field]
            assert abs(v*unit/n-px) < (0.005 if field=='mark2021' else 0.00005)
        end=(record['cash']+record['right_mtm']+record['common_mtm'])/record['reverse_split']
        out[s]=dict(factor=end/p,factor2022=q/p,**record)
    (BASE/'returns.json').write_text(json.dumps(out,indent=2)+'\n')
    print({k:(v['factor2022'],v['factor']) for k,v in out.items()})
if __name__=='__main__':run()
