"""Extract annual statement fields for G09 rows from SEC quarterly Financial Statement Data Sets."""
import subprocess,json,gzip,glob,os,sys
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
from pathlib import Path
tags='PaymentsToAcquirePropertyPlantAndEquipment PaymentsForAdditionsToPropertyPlantAndEquipment CommonStockSharesOutstanding CashAndCashEquivalentsAtCarryingValue LongTermDebtNoncurrent LongTermDebtCurrent LongTermDebt DebtCurrent ShortTermBorrowings'.split()
def pull(p):
    using={r['id']:r['end'].replace('-','') for r in rows}
    data=defaultdict(lambda:defaultdict(set))
    with subprocess.Popen(['unzip','-p',p,'num.txt'],stdout=subprocess.PIPE) as src:
        with subprocess.Popen(['grep','-aF']+sum([['-e','\t'+t+'\t'] for t in tags],[]),stdin=src.stdout,stdout=subprocess.PIPE,env=os.environ|{'LC_ALL':'C'}) as proc:
            for line in proc.stdout:
                a=line.split(b'\t')
                k=a[0].decode()
                if k not in using or a[3].decode()!=using[k] or not a[8].strip() or any(a[6:8]):continue
                if a[4]!=(b'4' if a[1].startswith(b'Payments') else b'0'):continue
                if a[5]!=(b'shares' if a[1].startswith(b'Common') else b'USD'):continue
                data[k][a[1].decode()].add(float(a[8])/1e6)
    return {k:{t:next(iter(v)) for t,v in d.items() if len(v)==1} for k,d in data.items()}
if __name__=='__main__':
    rows=json.load(gzip.open('../gauntlet-09/sec/panel.json.gz'))
    files=sorted(Path(sys.argv[1]).glob('201[123]q*.zip'))
    assert len(files)==12
    with ThreadPoolExecutor(4) as pool:
        out={k:v for d in pool.map(pull,files) for k,v in d.items()}
    json.dump(out,open('../d12.json','w'))
    print(len(out))
