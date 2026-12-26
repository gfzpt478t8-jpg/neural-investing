"""Rebuild SEC original-filing matched panel from repository root."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from zipfile import ZipFile
import subprocess,json,gzip,hashlib
from collections import defaultdict, Counter
from datetime import datetime
from statistics import median
import sys
CACHE=Path(__file__).resolve().parents[1]/'cache14'
CACHE.mkdir(exist_ok=True)
YEARS=(2013,2026)
def url(y,q):
    if y==2013:return f'https://www.sec.gov/files/structureddata/data/form-13f-data-sets/2013q{q}_form13f.zip'
    part={3:'01jun2026-31aug2026',4:'01sep2026-30nov2026'}[q]
    return f'https://www.sec.gov/files/datastandardsinnovation/data/form-13f-data-sets/{part}_form13f.zip'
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
    return (3,4)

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
                if date<=f'{y}-11-30':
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

def collect(y):
    valid,labels,sources=filings(y)
    managers={}
    for c,i in sorted(valid):
        if i or (c,1) not in valid:continue
        a,d,_,_=valid[c,0]
        b,e,_,_=valid[c,1]
        managers[c]=[labels[b],a,d,b,e]
    securities={}
    multiplier=1000 if y==2013 else 1
    for q in qs(y):
        accs={acc.encode():(c,i) for (c,i),(acc,_,_,j) in valid.items() if q==j and c in managers}
        for (c,i),name,k,v,n in positions(y,q,accs):
            if not k or n<=0:continue
            if k not in securities:securities[k]=[set(),[],[],{}]
            rec=securities[k]
            rec[0].add(name.decode('latin1').strip())
            if v>0:rec[i+1].append(multiplier*v/n)
            rec[3].setdefault(c,[0,0])[i]+=n
        print(y,q,len(securities),len(managers),flush=True)
    breadth=Counter(c for rec in securities.values() for c,(x,_) in rec[3].items() if x)
    managers={c:m for c,m in managers.items() if breadth[c]>=20}
    result={}
    for k in sorted(securities):
        names,prior,current,counts=securities.pop(k)
        owned={c:v for c,v in counts.items() if c in managers}
        if not owned:continue
        result[k.decode('latin1')]=[sorted(names),median(prior) if prior else None,
                                    median(current) if current else None,owned]
    return dict(managers=managers,securities=result,sources=sources)

def split(p,q,positions):
    # Heuristic only. Price anchors use all paired reporting managers.
    if not p or not q or len(positions)<5:return 1
    ratios=[b/a for a,b in positions.values() if a and b]
    if len(ratios)<5:return 1
    typical=median(ratios)
    sizes=(1.25,4/3,1.5,2,2.5,3,4,5,6,7,8,9,10,12,15,20,25,30,40,50,100)
    ratio=min(sizes+tuple(1/n for n in sizes),key=lambda n:abs(typical/n-1))
    if abs(typical/ratio-1)>.05 or abs(q*ratio/p-1)>.35:return 1
    return ratio if sum(abs(r/ratio-1)<=.1 for r in ratios)*2>=len(ratios) else 1

def valid_id(k):
    if len(k)!=9 or not k[:8].isascii() or not k[:8].isalnum() or not k[8].isdigit():return False
    digits=[int(c,36)*(i%2+1) for i,c in enumerate(k[:8])]
    return (sum(v//10+v%10 for v in digits)+int(k[-1]))%10==0

def enrich(data):
    stats={c:dict(n=0,sold=0,exited=0,value=0.,liquidated=0.,unpriced=0,current=0,invalidPrior=0,invalidCurrent=0,reliableValue=0.) for c in data['managers']}
    splits={}
    for k,(_,p,q,counts) in data['securities'].items():
        ratio=split(p,q,counts)
        valid=valid_id(k)
        reliable=valid and sum(x>0 for x,y in counts.values())>=5
        if ratio!=1:splits[k]=ratio
        for c,(x,y) in counts.items():
            d=stats[c]
            if y:
                d['current']+=1
                d['invalidCurrent']+=not valid
            if not x:continue
            d['n']+=1
            d['invalidPrior']+=not valid
            d['sold']+=y<x*ratio-1e-6
            d['exited']+=not y
            if not p:
                d['unpriced']+=1
                continue
            d['value']+=p*x
            if reliable:d['reliableValue']+=p*x
            d['liquidated']+=p*max(0.,x-y/ratio)
    for d in stats.values():
        assert d['n']>=20 and d['exited']<=d['sold']<=d['n']
        d['invalidPrior']/=d['n']
        d['invalidCurrent']=d['invalidCurrent']/d['current'] if d['current'] else 1.
        d['reliableValue']=d['reliableValue']/d['value'] if d['value'] else 0.
        d['sold']/=d['n']
        d['exited']/=d['n']
        d['liquidated']=d['liquidated']/d['value'] if d['value'] else None
    data.update(splits=splits,stats=stats)
    return data

def save(y,data):
    temp=CACHE/f'{y}.partial'
    with temp.open('wb') as f,gzip.GzipFile(filename='',mode='wb',fileobj=f,compresslevel=2,mtime=0) as out:
        out.write(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode())
    temp.rename(CACHE/f'{y}.json.gz')
    print(y,len(data['managers']),len(data['securities']),len(data['splits']))

if __name__=='__main__':
    download()
    for year in YEARS:
        save(year,enrich(collect(year)))
