from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
G=ROOT.parent/'gauntlet-17-veto'
sys.path.insert(0,str(G))
from localdata import read as load,save as dump
from providers import compare
from veto import flags,trend

def read(n):return load(ROOT/n)
def save(n,x):dump(str(ROOT/n),x)
def facts(y):return (read if y>=2019 else load)(f'facts{y}.json.gz')
cfg=read('protocol.json')
def reconcile():
    pairs=load('providers.json.gz')|read('providers2018.json.gz')
    pairs={k:p for k,p in pairs.items() if all(r['filedDate']<=str(int(k[:4])+1)+'-03-25' for r in p['filings'])}
    votes,skip=compare(pairs)
    return votes,dict(pairs=len(pairs)-len(skip),skipped=skip,positions=sum(v.total()for v in votes.values()))

if __name__=='__main__':
    cache=ROOT.parent/'cache18'
    data={}
    for path in sorted(cache.glob('*.fin')):
        k=path.stem
        y,c=k.split('-')
        a=load(path)
        b=load(path.with_suffix('.form'))
        data[k]=dict(filings=a['filings'],provenance=b['provenance']['q2Filings'],
            url=f'https://formthirteen.com/api/v1/edgar/forms/13f/holdings/{c}/{y}-Q3/{y}-Q4',
            finance=a['rows'],form=[[r['cusip'],r['sshPrnamt']]for r in b['holdings'] if not r['putCall'] and r['sshPrnamtType']=='SH'])
    save('providers2018.json.gz',data)
    print(reconcile()[1])
