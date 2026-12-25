from fetch import *
from scan import tags
import html as html_lib
import re
dest=Path('/tmp/reports02'); dest.mkdir(exist_ok=True)
def get(url,p):
    if p.exists():return True
    time.sleep(.45)
    return not subprocess.run(['curl','-fsSL','--max-time','30','-A','NeuralInvestingResearch/1.0',url,'-o',str(p)]).returncode
def report(pair):
    s,c=pair
    a=[r for t,r in tags(s)]
    if not a:return
    accn=max(a,key=lambda r:r['filed'])['accn']
    base=f"https://www.sec.gov/Archives/edgar/data/{int(c)}/{accn.replace('-','')}/"
    p=dest/(s+'.json')
    if not get(f'https://data.sec.gov/submissions/CIK{int(c):010d}.json',p):return
    j=json.load(p.open())['filings']['recent']
    if accn not in j['accessionNumber']: print(s,'not in recent',flush=True);return
    url=base+j['primaryDocument'][j['accessionNumber'].index(accn)]
    (dest/(s+'.url')).write_text(url)
    if not get(url,dest/s):print('failed',s,url,flush=True);return
    html=(dest/s).read_text(errors='ignore')
    text=" ".join(html_lib.unescape(re.sub("<[^>]*>", " ", html[:280000])).split())
    (dest/(s+'.cover')).write_text(text)
    print(s,len(html),flush=True)
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(3) as ex:list(ex.map(report,json.load(open('ids.json')).items()))
