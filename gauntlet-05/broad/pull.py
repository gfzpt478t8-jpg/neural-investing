"""Condense SEC Financial Statement Data Sets. Optional online rebuild."""
from pathlib import Path
import subprocess,zipfile,io,csv,json
from collections import defaultdict
root=Path(__file__).parent
def run(y):
 url=f'https://www.sec.gov/files/dera/data/financial-statement-data-sets/{y}q1.zip'
 p=Path('/tmp/fs'+str(y)[2:]+'.zip')
 if not p.exists():subprocess.run(['curl','-fsSL','--retry','2','--max-time','120',url,'-o',str(p)],check=True)
 z=zipfile.ZipFile(p)
 firms={}
 for r in csv.DictReader(io.TextIOWrapper(z.open('sub.txt'),encoding='latin1'),delimiter='\t'):
    if r['form']!='10-K' or r['period']!=str(y-1)+'1231' or r['fp']!='FY' or r['countryinc']!='US':continue
    firms[r['adsh']]={k:r[k]for k in ('cik','name','sic','filed','period','adsh')}
 tags={x.encode()for x in ('Revenues','SalesRevenueNet','RevenueFromContractWithCustomerExcludingAssessedTax','OperatingIncomeLoss','Assets','Liabilities','StockholdersEquity')}
 data=defaultdict(lambda:defaultdict(set))
 with z.open('num.txt')as stream:
    header=next(stream).decode().strip().split('\t');q=header.index('value')
    for line in stream:
        a=line.split(b'\t')
        if a[1]not in tags or a[5]!=b'USD' or a[3]!=str(y-1).encode()+b'1231' or any(a[6:q])or not a[q].strip():continue
        k=a[0].decode()
        if k not in firms or not a[2].startswith(b'us-gaap') or a[4]!=(b'0'if a[1]in [b'Assets',b'Liabilities',b'StockholdersEquity']else b'4'):continue
        data[k][a[1].decode()].add(float(a[q])/1e6)
 for k,r in firms.items():
    r.update({t:next(iter(v))for t,v in data[k].items()if len(v)==1})
 dest=root/f'{y}.json';dest.write_text(json.dumps(dict(url=url,rows=list(firms.values())),ensure_ascii=True))
 print(y,len(firms),len(data),flush=True)
 if y!=2022:p.unlink()
if __name__=='__main__':
 for y in [2022,2025,2021,2024,2020,2019,2018,2017,2016,2015,2023,2026]:
    if not (root/f'{y}.json').exists():run(y)
