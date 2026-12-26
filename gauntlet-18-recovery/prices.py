"""Rebuild historical close and dividend-adjusted prices with independent December price anchors."""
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

def anchors(path,year):
    files=defaultdict(list)
    with ZipFile(path) as z:
        for line in z.read('SUBMISSION.tsv').splitlines()[1:]:
            acc,day,kind,c,report=line.split(b'\t')[:5]
            if report!=f'31-DEC-{year-1}'.encode() or not kind.startswith(b'13F-HR'):continue
            if datetime.strptime(day.decode(),'%d-%b-%Y').date().isoformat()<=f'{year}-03-25':files[c].append((acc,kind))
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

def match(names,out,idx,day):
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


from concurrent.futures import ProcessPoolExecutor
stock=P.parent/'stock.zip'

def read(path):
    with gzip.open(path) as f:return json.load(f)
def save(path,data):
    packed=json.dumps(data,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
    path.write_bytes(gzip.compress(packed,mtime=0))

def extract():
    with ZipFile(stock) as z:
        with z.open('symbols_valid_meta.csv') as f:
            names={r['Symbol']:r['Security Name'] for r in csv.DictReader(io.TextIOWrapper(f,encoding='latin1'))
                if r['Test Issue']=='N' and r['ETF']=='N' and r['Symbol'].isalpha() and len(r['Symbol'])<=5}
        dates=[r[:10].decode() for r in z.read('etfs/SPY.csv').splitlines()[1:]]
        def last(y,m):return max(d for d in dates if d[:7]==f'{y}-{m:02}')
        calendar={y:last(y,3) for y in range(2014,2021)}
        december={y:last(y-1,12) for y in range(2014,2020)}
        days={d.encode() for d in list(calendar.values())+list(december.values())}
        out={}
        for path in z.namelist():
            t=Path(path).stem
            if t not in names and t not in ('SPY','IWM'):continue
            q={}
            for line in z.read(path).splitlines():
                if line[:10] not in days or b'null' in line:continue
                a=line.split(b',')
                if not all(a[4:6]):continue
                vals=list(map(float,a[4:6]))
                if all(math.isfinite(x) and x>0 for x in vals):
                    q[a[0].decode()]=[float(format(x,'.9g')) for x in vals]
            if q:out[t]=q
    prior=read(P.parent/'gauntlet-17-veto/prices.json.gz')
    checks=0
    for y in range(2014,2020):
        assert calendar[y]==prior['calendar'][str(y)][0]
        if y<2019:assert december[y]==prior['december'][str(y)]
    for t,q in prior['quotes'].items():
        for d,p in q.items():
            if d.encode() in days:
                assert p==out[t][d]
                checks+=1
    save(P/'prices.json.gz',dict(calendar=calendar,december=december,quotes=out,
        checks=dict(consistentG17=checks),sources={'https://www.kaggle.com/datasets/jacksoncrow/stock-market-dataset':digest(stock)}))
    print(calendar,december,checks,flush=True)
    return names,out,december

def index(year):
    path=P.parent/'cache17'/f'{year}13f.zip' if year<2019 else P.parent/'cache18/2019q1_form13f.zip'
    idx=anchors(path,year)
    print(year,len(idx),flush=True)
    return year,idx,digest(path)

if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool:
        indices=pool.map(index,range(2014,2020))
        names,out,december=extract()
        data={}
        for y,idx,sha in indices:
            links=match(names,out,idx,december[y])
            data[y]=dict(links=links,sha256=sha,cutoff=f'{y}-03-25',
                url=f'https://www.sec.gov/files/structureddata/data/form-13f-data-sets/{y}q1_form13f.zip')
            print(y,len(links),flush=True)
        save(P/'anchors.json.gz',data)
