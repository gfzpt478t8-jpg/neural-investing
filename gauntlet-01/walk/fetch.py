from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
import json,re,subprocess
from pathlib import Path
srcs=dict(ADBE='adobe',MSFT='microsoft',ORCL='oracle',CRM='salesforce',INTU='intuit',ADSK='autodesk',CDNS='cadence-design-systems',SNPS='synopsys',FICO='fico',PTC='ptc')
def fetch(pair):
    ticker,slug=pair
    url=f'https://companiesmarketcap.com/{slug}/marketcap/'
    raw=subprocess.check_output(['curl','-sSL','--max-time','20',url],encoding='utf8')
    data=json.loads(re.search(r'\bdata = (\[.*?\]);?',raw).group(1))
    by_date={datetime.fromtimestamp(row['d'],tz=timezone.utc).date().isoformat(): row['m'] for row in data}
    print(ticker,re.search(r'<title>(.*?)</title>',raw).group(1),[p for p in by_date.items() if p[0].startswith('2023-12')][-1],re.findall(r'2023</td><td>([^<]*)',raw)[:1],flush=True)
    assert ticker in re.search(r'<title>(.*?)</title>',raw).group(1)
    chosen={}
    for y in range(2015,2025):
        d=max(k for k in by_date if k<=str(y)+'-11-30')
        assert d>=str(y)+'-10-25'
        chosen[d]=by_date[d]
    return ticker,dict(url=url,market_cap_100k_USD=chosen)
if __name__=='__main__':
    with ThreadPoolExecutor(max_workers=3) as pool:
        out={}
        for f in [pool.submit(fetch,x) for x in srcs.items()]:
            try:
                ticker,r=f.result()
                out[ticker]=r
            except Exception as e:
                print(e)
        Path('caps.json').write_text(json.dumps(out,indent=2))
