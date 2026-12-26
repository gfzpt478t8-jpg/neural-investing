"""Recover additional 10-K filings missing from G09's sales/EBIT-selected records."""
from statements import f,P,G,ThreadPoolExecutor
import csv,io,zipfile,subprocess,hashlib,os
from collections import defaultdict
from datetime import datetime
cache=P.parent/'cache15'/'additional'
cache.mkdir(exist_ok=True)
years=range(2014,2026)
universe=f.load(G/'universe.json.gz')
tags=set('NetIncomeLoss ProfitLoss NetIncomeLossAvailableToCommonStockholdersBasic PaymentsForRepurchaseOfCommonStock ProceedsFromIssuanceOfCommonStock'.split())|f.flows
stock=f.stock|{'PreferredStockValue','AssetsCurrent'}
def get(y):
    name=f'{y}q1'
    dst=cache/(name+'.json.gz')
    if dst.exists():return
    ids={r['cik'] for r in universe if r['y'] in (y-1,y)}
    z=cache/(name+'.zip')
    url='https://www.sec.gov/files/dera/data/financial-statement-data-sets/'+name+'.zip'
    if not z.exists():subprocess.run(['curl','-fsSL','--retry','2',url,'-o',str(z)],check=True)
    with zipfile.ZipFile(z) as data:
        rows={r['adsh']:r for r in csv.DictReader(io.TextIOWrapper(data.open('sub.txt'),encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE)
             if r['cik'] in ids and r['form']=='10-K' and r['fp']=='FY'}
        k=data.open('num.txt').readline().split().index(b'value')
    facts=defaultdict(lambda:defaultdict(set))
    args=['grep','-aF']+sum((['-e',a+'\t']for a in rows),[])
    with subprocess.Popen(['unzip','-p',str(z),'num.txt'],stdout=subprocess.PIPE) as src:
        with subprocess.Popen(args,stdin=src.stdout,stdout=subprocess.PIPE,env=os.environ|{'LC_ALL':'C'}) as proc:
            for line in proc.stdout:
                v=line.split(b'\t');a=v[0].decode();t=v[1].decode()
                if a not in rows or t not in tags|stock:continue
                if not v[2].startswith(b'us-gaap/') or v[3].decode()!=rows[a]['period'] or v[5]!=b'USD' or any(v[6:k]) or not v[k].strip():continue
                if v[4]!=(b'4' if t in tags else b'0'):continue
                facts[a][t].add(float(v[k])/1e6)
        assert proc.returncode==0
    assert src.returncode==0
    def date(s):return datetime.strptime(s,'%Y%m%d').date().isoformat()
    result={a:dict(cik=r['cik'],filed=date(r['filed']),end=date(r['period']),facts={t:next(iter(v)) for t,v in facts[a].items() if len(v)==1})for a,r in rows.items()}
    f.save(dst,dict(url=url,sha256=hashlib.sha256(z.read_bytes()).hexdigest(),rows=result))
    print(y,len(result),flush=True)
    z.unlink()
if __name__=='__main__':
    with ThreadPoolExecutor(4)as pool:list(pool.map(get,years))
    f.save(P/'additional.json.gz',{str(y):f.load(cache/f'{y}q1.json.gz')for y in years})
