from lock import *
import zipfile,io,subprocess
def inspect():
    rows={}
    cus={x['cusip']:x['ticker']for x in lock()}
    for q,dd,day in [('202412b','20241223','2024-12-20'),('202501a','20250102','2024-12-31'),('202601a','20260102','2025-12-31')]:
        p=Path('/tmp/g03-ret')/q
        url='https://www.sec.gov/files/data/fails-deliver-data/cnsfails'+q+'.zip'
        a=zipfile.ZipFile(p.with_suffix('.zip') if p.with_suffix('.zip').exists()else io.BytesIO(subprocess.check_output(['curl','-fsSL','--max-time','45',url])))

        for row in a.read(a.namelist()[0]).decode('latin1').splitlines()[1:]:
            rec=row.split('|')
            if len(rec)!=6:continue
            d,c,t,qty,n,price=rec
            if dd!=d or c not in cus or price=='.':continue
            rows.setdefault(cus[c],{})[day]=dict(source=url,ticker=t,cusip=c,settled=d,price=float(price))
    return rows
if __name__=='__main__':save('crosscheck.json',inspect())
