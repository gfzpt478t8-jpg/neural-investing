from pathlib import Path
import json,subprocess
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parent
cache=P.parent/'cache14'
ids='0001103804 0001350694 0001167483 0001061165 0001067983 0001029160 0001336528 0001035674 0001569205 0001336528 0001536411 0001423053'.split()
def pull(pair):
    y,c=pair
    path=cache/f'{y}-{c}.form'
    url=f'https://formthirteen.com/api/v1/edgar/forms/13f/holdings/{c}/{y}-Q2/{y}-Q3'
    if not path.exists():
        subprocess.run(['curl','-sSL','--max-time','55',url,'-o',str(path)])
    return path.exists()
if __name__=='__main__':
    with ThreadPoolExecutor(5) as pool:print(sum(pool.map(pull,[(y,c)for y in [2013,2026]for c in sorted(set(ids))])))
