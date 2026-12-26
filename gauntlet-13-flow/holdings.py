"""Rebuild SEC original-filing matched panel from repository root."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile
import subprocess,json,gzip,hashlib
from collections import defaultdict, Counter
from datetime import datetime
from statistics import median
import sys
CACHE=Path(__file__).resolve().parents[1]/'cache13'
CACHE.mkdir(exist_ok=True)
YEARS=range(2014,2025)
def url(y,q):
    part=f'{y}q{q}' if y<2024 else {3:'01jun2024-31aug2024',4:'01sep2024-30nov2024',5:'01dec2024-28feb2025'}[q]
    return f'https://www.sec.gov/files/structureddata/data/form-13f-data-sets/{part}_form13f.zip'
def pull(pair):
    y,q=pair
    path=CACHE/f'{y}q{q}.zip'
    if not path.exists():
        temp=path.with_suffix('.tmp')
        subprocess.run(['curl','-fsSL','--retry','3',url(y,q),'-o',str(temp)],check=True)
        with ZipFile(temp) as z:assert 'INFOTABLE.tsv' in z.namelist()
        temp.rename(path)
    print(path,flush=True)
def download():
    with ThreadPoolExecutor(5) as pool:list(pool.map(pull,[(y,q) for y in YEARS for q in qs(y)]))

def qs(y):
    return (3,4,5) if y==2024 else (3,4)

def filings(y):
    periods=[f'30-JUN-{y}',f'30-SEP-{y}']
    rec=defaultdict(list)
    names={}
    sources={}
    for q in qs(y):
        path=CACHE/f'{y}q{q}.zip'
        sources[url(y,q)]=hashlib.sha256(path.read_bytes()).hexdigest()
        with ZipFile(path) as z:
            for line in z.read('SUBMISSION.tsv').decode('latin1').splitlines()[1:]:
                acc,d,kind,cik,period=line.split('\t')[:5]
                cik=cik.zfill(10)
                if not kind.startswith('13F-HR') or period not in periods:continue
                date=datetime.strptime(d,'%d-%b-%Y').date().isoformat()
                if date<=f'{y}-12-20':
                    rec[cik,periods.index(period)].append((acc,date,kind,q))
            for line in z.read('COVERPAGE.tsv').decode('latin1').splitlines()[1:]:
                cols=line.split('\t')
                names[cols[0]]=cols[9]
    valid={key:v[0] for key,v in rec.items() if len(v)==1 and v[0][2]=='13F-HR'}
    return valid,names,sources

def positions(y,q,accs):
    with ZipFile(CACHE/f'{y}q{q}.zip') as z,z.open('INFOTABLE.tsv') as f:
        for line in f:
            if line[:20] not in accs: continue
            acc,_,name,_,cusip,_,value,n,unit,opt,_=line.split(b'\t',10)
            if unit!=b'SH' or opt:continue
            yield accs[acc],name,cusip.strip().upper(),int(value),int(n)

def select():
    valid,_,_=filings(2014)
    totals=Counter()
    for q in qs(2014):
        accs={acc.encode():c for (c,i),(acc,_,_,j) in valid.items() if i==0 and q==j}
        if accs:
            for c,_,_,value,_ in positions(2014,q,accs):totals[c]+=value
    core=sorted(totals,key=lambda c:(-totals[c],c))[:100]
    fixed='0000102909 0000093751 0001214717 0001364742 0000354204 0000902219 0001103804'.split()
    ids=sorted(set(core+fixed))
    (CACHE/'cohort.json').write_text(json.dumps({c:totals[c] for c in ids}))
    return ids

def process(y):
    ids=set(json.loads((CACHE/'cohort.json').read_text()))
    ids.update(json.loads(Path(__file__).with_name('extra.json').read_text()))
    valid,labels,sources=filings(y)
    managers={}
    for c in sorted(ids):
        if (c,0) not in valid or (c,1) not in valid: continue
        a,d,_,_=valid[c,0]
        b,e,_,_=valid[c,1]
        managers[c]=[labels[b],a,d,b,e]
    securities={}
    multiplier=1000 if y<=2022 else 1
    for q in qs(y):
        accs={acc.encode():(c,i) for (c,i),(acc,_,_,j) in valid.items() if q==j and c in managers}
        if not accs: continue
        for (c,i),name,k,v,n in positions(y,q,accs):
            if not k or n<=0: continue
            if k not in securities:securities[k]=[set(),[],[],{}]
            rec=securities[k]
            rec[0].add(name.decode('latin1').strip())
            if v>0:rec[i+1].append(multiplier*v/n)
            rec[3].setdefault(c,[0,0])[i]+=n
    result={}
    for k,(names,prior,current,counts) in securities.items():
        result[k.decode('latin1')]=[sorted(names),median(prior) if prior else None,
                                    median(current) if current else None,counts]
    data=dict(managers=managers,securities=result,sources=sources)
    tmp=CACHE/f'{y}.partial'
    tmp.write_bytes(gzip.compress(json.dumps(data,sort_keys=True,separators=(',',':')).encode(),compresslevel=2,mtime=0))
    tmp.rename(CACHE/f'{y}.json.gz')
    print(y,len(managers),len(result),flush=True)

def build():
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(5) as pool:list(pool.map(process,YEARS))

if __name__=='__main__':
    download()
    select()
    build()
