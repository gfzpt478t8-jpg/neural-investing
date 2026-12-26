"""Reconstruct the SEC panel from quarterly Financial Statement Data Sets."""
from pathlib import Path
import csv,gzip,hashlib,io,json,os,subprocess,tempfile,time,zipfile
from collections import defaultdict, Counter
ROOT=Path(__file__).resolve().parent
Q=[f'{y}q{q}' for y in range(2009,2027) for q in range(1,5) if (y,q)<=(2026,3)]
TAGS=('Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax')
OP='OperatingIncomeLoss'
def url(q):return 'https://www.sec.gov/files/dera/data/financial-statement-data-sets/'+q+'.zip'
def iso(d):return f'{d[:4]}-{d[4:6]}-{d[6:]}'
def extract(q,p):
    H=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):H.update(chunk)
    with zipfile.ZipFile(p) as z:
        with z.open('sub.txt') as sf:
            firms={r['adsh']:r for r in csv.DictReader(io.TextIOWrapper(sf,encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE)
                if r['form']=='10-K' and r['fp']=='FY' and r['countryinc']=='US' and int(r['sic'] or 0)>0 and not 6000<=int(r['sic'])<7000}
        with z.open('num.txt') as ns:
            hd=ns.readline().decode().strip().split('\t');k=hd.index('value')
            assert hd[:6]==['adsh','tag','version','ddate','qtrs','uom']
    data=defaultdict(lambda:defaultdict(set))
    # Filter a multi-gigabyte file without retaining the decompressed dataset.
    with subprocess.Popen(['unzip','-p',str(p),'num.txt'],stdout=subprocess.PIPE)as src:
        args=['grep','-aF']+sum((['-e','\t'+t+'\tus-gaap/'] for t in TAGS+(OP,)),[])
        with subprocess.Popen(args,stdin=src.stdout,stdout=subprocess.PIPE,env=os.environ|{'LC_ALL':'C'})as proc:
            for line in proc.stdout:
                a=line.split(b'\t');key=a[0].decode()
                if key not in firms or a[4]!=b'4' or a[5]!=b'USD' or any(a[6:k]) or not a[k].strip():continue
                if a[3].decode()!=firms[key]['period']:continue
                data[key][a[1].decode()].add(float(a[k]))
        assert proc.returncode==0 or (not firms and proc.returncode==1)
    assert src.returncode==0
    status=Counter();out=[]
    for key,r in firms.items():
        d=data[key]
        rev=set.union(*(d[t] for t in TAGS))
        reason=('missing' if not rev or not d[OP] else 'ambiguous' if len(rev)!=1 or len(d[OP])!=1 else 'nonpositive' if next(iter(rev))<=0 else 'accepted')
        status[reason]+=1
        row=dict(cik=str(int(r['cik'])),industry=int(r['sic'])//100,name=r['name'],id=key,end=iso(r['period']),filed=iso(r['filed']),status=reason)
        if reason=='accepted':
            s=next(iter(rev))
            row.update(s=s/1.e6,m=next(iter(d[OP]))/s,tag=next(t for t in TAGS if d[t]))
        out.append(row)
    result=dict(source=url(q),sha256=H.hexdigest(),eligible_filing_count=len(firms),status=status)
    print(q,len(firms),dict(status),flush=True)
    return dict(coverage=result,rows=out)
def combine(chunks):
    pool={};coverage={}
    for q in Q:
        if q not in chunks:continue
        z=chunks[q];coverage[q]=z['coverage']
        for r in sorted(z['rows'],key=lambda x:(x['filed'],x['id'])):
            pool.setdefault((r['cik'],r['end']),r)
    rows=[{k:v for k,v in x.items() if k!='status'} for x in pool.values() if x['status']=='accepted']
    classifications=[{k:x[k] for k in ('cik','filed','id','industry','status')} for x in pool.values()]
    (ROOT/'allcodes.json.gz').write_bytes(gzip.compress(json.dumps(classifications,separators=(',',':')).encode(),mtime=0))
    count=sum(x['eligible_filing_count'] for x in coverage.values())
    stats=dict(quarters=coverage,absent=[q for q in Q if q not in chunks],issuer_periods=len(pool),duplicates=count-len(pool),accepted=len(rows),issuers=len(set(r['cik'] for r in rows)))
    (ROOT/'coverage.json').write_text(json.dumps(stats,indent=1))
    (ROOT/'panel.json.gz').write_bytes(gzip.compress(json.dumps(rows,allow_nan=False,separators=(',',':')).encode(),mtime=0))
    print({k:v for k,v in stats.items() if k!='quarters'})
if __name__=='__main__':
    chunks={}
    with tempfile.TemporaryDirectory() as d:
        for q in Q:
            time.sleep(.5)
            p=Path(d)/(q+'.zip')
            subprocess.run(['curl','-fsSL','--max-time','180','--retry','2',url(q),'-o',str(p)],check=True)
            chunks[q]=extract(q,p)
            p.unlink()
    combine(chunks)
