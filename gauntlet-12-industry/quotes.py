"""Price endpoints only. Monthly StockAnalysis bars use month-start labels."""
import json,subprocess,csv,io,zipfile,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from datetime import datetime
import time

def one(t):
    path=Path('../q12')/t
    if not path.exists():
        url=f'https://api.stockanalysis.com/api/symbol/s/{t}/history?range=Max&period=Monthly'
        p=subprocess.run(['curl','-fsSL','--retry','1','--max-time','15',url],capture_output=True)
        if p.returncode:return {}
        path.write_bytes(p.stdout)
    try:
        data=json.loads(path.read_bytes())['data']
        return {r['t'][:7]:[r['c'],r['a']] for r in data if r['t'][:7] in ('2025-02','2025-12','2026-02','2026-03','2026-11')}
    except (KeyError,ValueError,TypeError):return {}

def recent():
    Path('../q12').mkdir(exist_ok=True)
    names=[r['ticker'] for r in json.load(open('new.json'))]
    with ThreadPoolExecutor(5) as pool:
        out=dict(zip(names,pool.map(one,names)))
    json.dump(out,open('quotes26.json','w'),sort_keys=True)
    print(len(out),sum(len(d)==5 for d in out.values()))

def older():
    # https://www.kaggle.com/datasets/jacksoncrow/stock-market-dataset
    z=zipfile.ZipFile('../stock.zip')
    names={r['Symbol']:r['Security Name'] for r in csv.DictReader(io.TextIOWrapper(z.open('symbols_valid_meta.csv')))}
    out={}
    for t in json.load(open('targets.json')):
        path='stocks/'+t+'.csv'
        if path not in z.namelist():continue
        d={'name':names.get(t)}
        for line in z.read(path).splitlines():
            if line[:10] in (b'2012-11-30',b'2013-09-30',b'2013-11-29',b'2013-12-19',b'2013-12-31',b'2014-12-31'):
                a=line.decode().split(',')
                if 'null' not in a:d[a[0]]=[float(a[4]),float(a[5])]
        out[t]=d
    json.dump(out,open('quotes14.json','w'),sort_keys=True)
    print(len(out))
if __name__=='__main__':
    older()
    recent()
