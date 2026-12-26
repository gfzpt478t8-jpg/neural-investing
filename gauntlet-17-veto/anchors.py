"""Rebuild historical close and dividend-adjusted prices with independent June anchors."""
import csv,gzip,hashlib,io,json,math,re,sys
from collections import Counter,defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median
from zipfile import ZipFile

P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/'gauntlet-14-flow'))
from holdings import valid_id
def norm(s):
    s=re.sub(r'\b(CLASS [AB]|COMMON STOCK|COMMON SHARES|ORDINARY SHARES|SHARES OF COMMON STOCK)\b.*','',s.upper().replace('&',' AND '))
    s=re.sub(r'\b(INCORPORATED|INC|GROUP|GRP|HOLDINGS|HLDGS|CORPORATION|CORP|COM|COMMON|CO|COMPANY|THE|NEW|LTD|DE|DEL|LLC|PLC|CLASS|CL|STOCK)\b',' ',s.split('/')[0])
    return re.sub('[^A-Z0-9]','',s)

def anchors(path):
    files=defaultdict(list)
    with ZipFile(path) as z:
        for line in z.read('SUBMISSION.tsv').splitlines()[1:]:
            acc,day,kind,c,report=line.split(b'\t')[:5]
            if report!=f'31-DEC-{year-1}'.encode() or not kind.startswith(b'13F-HR'):continue
            if datetime.strptime(day.decode(),'%d-%b-%Y').date().isoformat()<=f'{year}-03-31':files[c].append((acc,kind))
        keep={rows[0][0] for rows in files.values() if len(rows)==1 and rows[0][1]==b'13F-HR'}
        names=defaultdict(Counter)
        values=defaultdict(dict)
        with z.open('INFOTABLE.tsv') as f:
            for line in f:
                if line[:20] not in keep:continue
                acc,_,name,_,k,_,v,n,u,opt,_=line.split(b'\t',10)
                if opt or u!=b'SH' or int(v)<=0 or int(n)<=0:continue
                k=k.decode('latin1').upper().strip()
                names[k][name.decode('latin1').strip()]+=1
                pair=values[k].setdefault(acc,[0,0])
                pair[0]+=int(v)*1000
                pair[1]+=int(n)
    idx=defaultdict(dict)
    for k,positions in values.items():
        if len(positions)<5 or not valid_id(k):continue
        ratios=[v/n for v,n in positions.values()]
        p=median(ratios)
        support=sum(abs(r/p-1)<.01 for r in ratios)
        if support<5 or support<len(ratios)*.75:continue
        for name,cnt in names[k].most_common():
            key=norm(name)
            if len(key)>=4 and cnt>=2:
                idx[key].setdefault(k,dict(cusip=k,p=p,name=name,support=support))
    return idx

def match(names,out,idx):
    sizes=(1,1.1,1.2,1.25,4/3,1.5,2,2.5,3,4,5,6,7,8,9,10,12,15,16,20,25,30,40,50,100)
    factors=sizes+tuple(1/n for n in sizes)
    matches={}
    for t,name in names.items():
        if day not in out.get(t,{}):continue
        options=idx[norm(name)]
        if len(options)!=1:continue
        anchor=next(iter(options.values()))
        scale=anchor['p']/out[t][day][0]
        if min(abs(scale/f-1) for f in factors)<=.01:matches[t]=dict(anchor,scale=scale)
    counts=Counter(r['cusip'] for r in matches.values())
    return {t:r for t,r in matches.items() if counts[r['cusip']]==1}

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

from localdata import read,save,cache,cfg
if __name__=='__main__':
    data={}
    for year in cfg['formation']:
        src=cache/f'{year}13f.zip'
        index=anchors(src)
        prices=read('prices.json.gz')
        day=prices['december'][str(year)]
        names={r['ticker']:r['security'] for r in read(f'facts{year}.json.gz') if r['ticker']}
        links=match(names,prices['quotes'],index)
        data[year]=dict(links=links,sha256=digest(src),
            url=f'https://www.sec.gov/files/structureddata/data/form-13f-data-sets/{year}q1_form13f.zip')
        print(year,len(links),flush=True)
    save('anchors.json.gz',data)
