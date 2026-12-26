"""Re-estimate industry market sensitivities with no post-November observations."""
from collections import Counter
import csv, hashlib, io, json, os, re, statistics, urllib.request, zipfile
from pathlib import Path
import numpy as np

P = Path(__file__).resolve().parent
BASE = 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/'
SOURCES = ('12_Industry_Portfolios_CSV', 'F-F_Research_Data_Factors_CSV', 'Siccodes12')

def source(name, metadata):
    file = name + '.zip'
    url = BASE + file
    if 'FRENCH_SOURCE_DIR' in os.environ:
        b = (Path(os.environ['FRENCH_SOURCE_DIR']) / file).read_bytes()
    else:
        with urllib.request.urlopen(url,timeout=60) as f:
            b = f.read()
    metadata[name] = dict(url=url, sha256=hashlib.sha256(b).hexdigest())
    with zipfile.ZipFile(io.BytesIO(b)) as archive:
        text = archive.read(archive.namelist()[0]).decode('latin1')
        metadata[name]['release'] = text.splitlines()[0] if name != 'Siccodes12' else 'French 12 industry definitions'
    return text.splitlines()

def monthly(lines,header):
    # Parse only the requested block. A second section contains equal-weighted returns.
    start=next(i for i,s in enumerate(lines) if s.strip().startswith(header))
    result={}
    for row in csv.reader(lines[start:]):
        if not result and row[0]=='':
            names=[s.strip() for s in row[1:]]
            continue
        if not row or not re.fullmatch('[0-9]{6}',row[0].strip()):
            break
        assert len(row)==1+len(names)
        date=int(row[0])
        assert date not in result
        result[date]=dict(zip(names,map(float,row[1:])))
    return result,names

def groups(lines,names):
    four={}
    for line in lines:
        if m:=re.match(r'^\s*(\d{1,2})\s+(\w+)',line):
            number,group=m.groups()
            assert names[int(number)-1]==group
        if m:=re.match(r'^\s*(\d{4})-(\d{4})',line):
            a,b=map(int,m.groups())
            for code in range(a,b+1):
                assert code not in four
                four[code]=group
    counts={str(i):dict(Counter(four.get(c,'Other') for c in range(i*100,(i+1)*100))) for i in range(100)}
    mapping={i:max(names,key=lambda group:count.get(group,0)) for i,count in counts.items()}
    assert mapping['49']=='Utils' and mapping['13']=='Enrgy' and mapping['80']=='Hlth'
    return mapping,counts

def main():
    meta={}
    raw,factors,definitions=[source(name,meta) for name in SOURCES]
    mark=next(i for i,s in enumerate(raw) if s.strip()=='Average Value Weighted Returns -- Monthly')
    portfolios,names=monthly(raw[mark+1:],',NoDur')
    ff,_=monthly(factors,',Mkt-RF')
    mapping,counts=groups(definitions,names)
    results,windows={},{}
    for y in range(2014,2025):
        dates=[(n//12)*100+n%12+1 for n in range((y-5)*12+11,y*12+11)]
        assert len(set(dates))==60 and dates[0]==100*(y-5)+12 and dates[-1]==100*y+11
        x=np.array([ff[d]['Mkt-RF'] for d in dates])
        rf=np.array([ff[d]['RF'] for d in dates])
        ind=np.array([[portfolios[d][group] for group in names] for d in dates])
        assert min(x.min(),rf.min(),ind.min())>-99
        excess=ind-rf[:,None]
        raw_b=np.linalg.lstsq(np.column_stack([np.ones(60),x]),excess,rcond=None)[0][1]
        estimates=np.clip((2*raw_b+1)/3,.6,1.5)
        for i,col in enumerate(excess.T):
            alt=statistics.covariance(x,col)/statistics.variance(x)
            assert abs(alt-raw_b[i]) < 1.e-12
        applied=dict(zip(names,estimates.round(10)))
        windows[str(y)] = dict(start=dates[0],end=dates[-1],n=60,ols=dict(zip(names,raw_b.round(10))),shrunk=applied)
        results[str(y)]={s:applied[group] for s,group in mapping.items()}
    audit=dict(sources=meta,month_rule='60 months ending November, current vintage',mapping_rule='Mode over 100 possible four-digit SIC codes per prefix. French ordering resolves ties. This can misclassify mixed groups.',mapping=mapping,counts=counts,windows=windows)
    for k,obj in [('betas',results),('audit',audit)]:
        path=P/(k+'.json')
        path.write_text(json.dumps(obj,sort_keys=True,allow_nan=False,indent=1)+'\n')
    print(len(results),'annual cutoffs,',len(names)*len(results),'OLS checks, range',min(min(r.values())for r in results.values()),max(max(r.values())for r in results.values()))

if __name__=='__main__':main()
