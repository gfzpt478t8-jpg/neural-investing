"""Run from restored repository root with SEC FSDS zip cache path as argument."""
from pathlib import Path
import json,sys,subprocess,os
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parent
cache=Path(sys.argv[1])
rows=json.loads((P/'new.json').read_text())
missing={r['id']:r for r in rows if not r['shares']}
def weighted(q):
    f=cache/(q+'.zip')
    records={}
    with subprocess.Popen(['unzip','-p',str(f),'num.txt'],stdout=subprocess.PIPE) as unzip:
        with subprocess.Popen(['grep','-aF','\tWeightedAverageNumberOfSharesOutstandingBasic\tus-gaap/'],env=os.environ|{'LC_ALL':'C'},stdin=unzip.stdout,stdout=subprocess.PIPE) as proc:
            for line in proc.stdout:
                a=line.split(b'\t')
                key=a[0].decode()
                if key not in missing or any(a[6:8]) or not a[8].strip():continue
                r=missing[key]
                if a[3].decode()!=r['end'].replace('-','') or a[4:6]!=[b'4',b'shares']:continue
                records.setdefault(r['ticker'],set()).add(float(a[8])/1e6)
        assert proc.returncode==0
    assert unzip.returncode==0
    return {k:next(iter(v)) for k,v in records.items() if len(v)==1 and min(v)>0}
with ThreadPoolExecutor(5) as pool:
    shares={k:v for part in pool.map(weighted,'2025q1 2025q2 2025q3 2025q4 2026q1'.split()) for k,v in part.items()}
(P/'weighted.json').write_text(json.dumps(shares,sort_keys=True))
print('Basic weighted average shares, millions:',shares)
