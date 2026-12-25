import csv,io,zipfile,subprocess
from peers import *
def run():
    syms={v['cik']for g in ['primary','dow']for v in read('baseline/'+g)['rows']}|{v['cik']for v in read('extra/positions')+read('baseline/berkshire')['positions']}
    out=[]
    for y in range(2013,2025):
        for q in ([1,2,3,4] if y in (2013,2014)else [1,3]):
            url=f'https://www.sec.gov/files/dera/data/financial-statement-data-sets/{y}q{q}.zip'
            p=Path(f'classdata/{y}q{q}.json')
            if not p.exists():
                a=subprocess.run(['curl','-fsSL','--max-time','60','--retry','1',url],capture_output=True,check=True)
                z=zipfile.ZipFile(io.BytesIO(a.stdout));rows=[]
                for x in csv.DictReader(io.TextIOWrapper(z.open('sub.txt'),encoding='latin1'),delimiter='\t',quoting=csv.QUOTE_NONE):
                    if x['cik'] in syms and x['form']in ('10-Q','10-K')and x['sic']:
                        d=x['filed'];rows.append(dict(cik=x['cik'],industry=int(x['sic'])//100,id=x['adsh'],filed=d[:4]+'-'+d[4:6]+'-'+d[6:]))
                p.write_text(json.dumps(dict(url=url,rows=rows)));print(p,len(rows),flush=True)
            out+=json.loads(p.read_text())['rows']
    save('classification',out)
if __name__=='__main__':run()
