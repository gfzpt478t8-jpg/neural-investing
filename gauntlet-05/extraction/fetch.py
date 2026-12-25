"""Public EDGAR Companyfacts, saved by CIK and condensed to relevant fields."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from time import sleep
import json,subprocess
root=Path('/tmp/gauntlet03-sec')
root.mkdir(exist_ok=True)
def url(cik):return f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json'
def cached(cik):return root/str(int(cik))
def read(p):return json.loads(Path(p).read_text())
def fetch(job):
    ticker,cik=job
    if not cik:return
    p=cached(cik)
    if p.exists():return
    existing=Path('/tmp/ed')/ticker
    if existing.is_file() and int(read(existing)['cik'])==int(cik):
        p.write_bytes(existing.read_bytes());return
    sleep(.5)
    t=p.with_suffix('.tmp')
    q=subprocess.run(['curl','-fsSL','--max-time','35','-A','NeuralInvestingResearch/1.0',url(cik),'-o',str(t)])
    if not q.returncode and int(read(t)['cik'])==int(cik): t.replace(p)
def batch(symbols):
    pairs={v.get('cik'):v.get('ticker') for v in symbols.values() if v.get('cik')}
    with ThreadPoolExecutor(3) as pool:list(pool.map(fetch,[(ticker,cik) for cik,ticker in pairs.items()]))
if __name__=='__main__':batch(read('../symbols.json'))
