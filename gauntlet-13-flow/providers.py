from zipfile import ZipFile
from collections import Counter
import json,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parent
cache=P.parent/'cache13'
def select():
    z=ZipFile(cache/'2014q3.zip')
    def rows(name):return [r.split('\t')for r in z.read(name+'.tsv').decode('latin1').splitlines()[1:]]
    keys={r[0]:r[3].zfill(10) for r in rows('SUBMISSION') if r[2]=='13F-HR' and r[4]=='30-JUN-2014'}
    a=sorted((-int(r[3] or 0),keys[r[0]]) for r in rows('SUMMARYPAGE') if r[0] in keys and 30<=int(r[2] or 0)<=180)
    return list(dict.fromkeys(k for _,k in a))[:80]

def pull(c):
    path=cache/(c+'.form')
    url=f'https://formthirteen.com/api/v1/edgar/forms/13f/holdings/{c}/2014-Q2/2014-Q3'
    if not path.exists():
        r=subprocess.run(['curl','-sSL','--max-time','35',url,'-o',str(path)])
        if r.returncode:return False
    try:return bool(json.loads(path.read_bytes()).get('holdings'))
    except ValueError:return False

if __name__=='__main__':
    a=select()
    (P/'extra.json').write_text(json.dumps(a))
    with ThreadPoolExecutor(4) as pool:print(sum(pool.map(pull,a)))
