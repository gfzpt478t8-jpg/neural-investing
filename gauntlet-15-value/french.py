"""Recompute the cached French benchmark offline or use --download to rebuild."""
import csv, hashlib, io, json, math, subprocess, sys
from pathlib import Path
from statistics import mean
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
BASE = 'https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/'
DETAIL = {'E-P':'port_form_ep', 'CF-P':'port_form_cfp', 'BE-ME':'form_btm', 'ME':'port_form_sz'}
PERIODS = [(1968,1989),(2015,2025)]
YEARS = [y for a,b in PERIODS for y in range(a,b+1)]

def parse(raw):
    with ZipFile(io.BytesIO(raw)) as z:
        lines = z.read(z.namelist()[0]).decode('latin1').splitlines()
    data = {}
    for i, line in enumerate(lines):
        if 'Returns --' not in line: continue
        key = ('VW' if 'Value' in line else 'EW', 'M' if 'Monthly' in line else 'A')
        header = [s.strip() for s in lines[i+1].split(',')]
        assert header[-10]=='Lo 10' and header[-1]=='Hi 10' and key not in data
        table = data[key] = {}
        for row in csv.reader(lines[i+2:]):
            if not row or not row[0].strip().isdigit():break
            date = int(row[0])
            assert date not in table
            table[date] = list(map(float,row[-10:]))
    annual = {}
    for w in ('EW','VW'):
        series = annual[w] = {}
        for year in YEARS:
            a = data[w,'A'][year]
            m = [data[w,'M'][100*year+i] for i in range(1,13)]
            assert len(a)==10 and min(a)>-99.99 and min(map(min,m))>-99.99
            for j in range(10):
                # Each published monthly percent and annual percent rounded to 0.01.
                lo,hi = [100*(math.prod(1+(v[j]+e)/100 for v in m)-1) for e in (-.005,.005)]
                assert lo-.005 <= a[j] <= hi+.005, (w,year,j,a[j],lo,hi)
            series[str(year)] = a
    return annual,lines[0].split('CRSP')[0].strip().split()[-1]

def download():
    sources,annual = {},{}
    for factor,detail in DETAIL.items():
        url = BASE+'ftp/Portfolios_Formed_on_'+factor+'_CSV.zip'
        raw = subprocess.check_output(['curl','-fsSL','--retry','2',url])
        annual[factor],version = parse(raw)
        sources[factor] = dict(url=url,detail=BASE+'Data_Library/det_'+detail+'.html',
                               sha256=hashlib.sha256(raw).hexdigest(),crsp=version)
    return dict(sources=sources, annualPct=annual,
        reference='Lakonishok, Shleifer and Vishny (1994), Contrarian Investment, Extrapolation, and Risk. https://doi.org/10.1111/j.1540-6261.1994.tb04772.x',
        method='US Kenneth French calendar-year returns with dividends, percent, columns D1 through D10. June sorts, changing membership. ME uses market equity. E, CF and book equity use prior fiscal year and prior December market equity as denominator. CF uses earnings, deferred taxes and common equity share of depreciation. High minus low decile for ratios. Small minus large for ME. Nonpositive bins omitted. EW equal weight and VW value weight.',
        inference='Independent benchmark with annual re-sorts. Windows begin January and fit fully inside each period. Compound each leg separately. Spreads are mean differences of leg returns in percentage points before costs. Windows overlap. Nonoverlap subset starts at first January and steps by horizon. No frozen April holdings, joint screens, universe match, strategy alpha or live validation implied.')

def summarize(years,series,k,reverse):
    pairs=[]
    for start in range(years[0],years[1]-k+2):
        legs=[math.prod(1+series[str(start+i)][j]/100 for i in range(k)) for j in (9,0)]
        a,b = legs[::-1] if reverse else legs
        pairs.append((100*(a-b),100*(a**(1/k)-b**(1/k))))
    def counts(rows):
        wins=sum(u>0 for u,v in rows)
        return dict(n=len(rows),wins=wins,winRate=round(wins/len(rows),6),
                    cumulativePP=round(mean(u for u,v in rows),6),
                    annualizedPP=round(mean(v for u,v in rows),6))
    return dict(**counts(pairs),nonoverlap=counts(pairs[::k]))

def summary(data):
    return {f'{a}-{b}':{f'{factor}_{w}':{str(k):summarize((a,b),s,k,factor=='ME')
                        for k in (1,3,5)} for factor,d in data['annualPct'].items()
                        for w,s in d.items()} for a,b in PERIODS}

if __name__=='__main__':
    dest = ROOT/'french.json'
    if '--download' in sys.argv:
        data = download()
        data['summary']=summary(data)
        dest.write_text(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False))
    data = json.loads(dest.read_text())
    assert summary(data)==data['summary']
    for period,r in data['summary'].items():
        for key,d in r.items():
            print(period,key,[(round(v['cumulativePP'],2),v['wins'],v['n']) for v in d.values()])
