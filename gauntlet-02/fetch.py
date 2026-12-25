from pathlib import Path
import concurrent.futures, json,subprocess,time
names=Path('names.txt').read_text().split()
cache=Path('/tmp/ed')
def fetch(pair):
    s,c=pair
    f=cache/s
    if f.exists():return
    time.sleep(.5)
    url=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(c):010d}.json'
    if subprocess.run(['curl','-fsSL','--max-time','35','-A','NeuralInvestingResearch/1.0',url,'-o',str(f)]).returncode:print('fail',s);return
    print(s,json.load(f.open())['entityName'])
if __name__=='__main__':
    cache.mkdir(exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        list(ex.map(fetch,json.load(open('ids.json')).items()))
