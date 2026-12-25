"""Cross-check dates chosen by vintage availability against official Treasury daily quotes."""
from pathlib import Path
import csv,io,subprocess,concurrent.futures,datetime,json
def read(n):return json.loads(Path(n+'.json').read_text())
def pull(y):
    p=Path('/tmp/treas06-'+str(y))
    url=f'https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml?data=daily_treasury_yield_curve&field_tdr_date_value={y}'
    if not p.exists():subprocess.run(['curl','-fsSL','--max-time','35','--retry','1',url,'-o',str(p)],check=True)
    from xml.etree import ElementTree as EL
    vals={}
    for e in EL.parse(p).getroot().findall('.//{*}properties'):
        z={a.tag.split('}')[-1]:a.text for a in e}
        vals[z['NEW_DATE'][:10]]=z
    dates=read('treasury')[y-2010]
    dt=dates['date'];slope=dates['ten']-dates['two']
    a,b=float(vals[dt]['BC_10YEAR']),float(vals[dt]['BC_2YEAR'])
    assert abs(a-b-slope)<.00001
    out=dict(source=url,asOf=f'{y}-09-30',date=dt,ten=a,two=b)
    if y>=2014:
        d=dates['decDate'];r=float(vals[d]['BC_10YEAR'])
        assert abs(r-dates['decTen'])<.00001
        out.update(decDate=d,decTen=r)
    print(y,out['date'],flush=True)
    return out
if __name__=='__main__':
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        out=list(pool.map(pull,range(2010,2025)))
    assert out==read('treasury')
