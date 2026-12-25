import re,datetime,json,subprocess
from pathlib import Path
for t,s in [('LRCX','lam-research'),('VEEV','veeva-systems'),('SPCX','spacex'),('ASML','asml')]:
 url='https://companiesmarketcap.com/'+s+'/stock-price-history/'
 x=subprocess.run(['curl','-LsS','--max-time','20',url],capture_output=True).stdout.decode(errors='ignore')
 try:
    a=json.loads(re.search(r'data = (\[.*?\]);?',x).group(1))
    ds={str(datetime.datetime.fromtimestamp(r['d'],datetime.timezone.utc).date()):round(r['v'],2)for r in a};day=max(d for d in ds if d<='2026-12-18')
    print(t,day,ds[day],max(ds))
    if day>='2026-12-14':Path('live/'+t+'.json').write_text(json.dumps(dict(date=day,spot=ds[day],ticker=t,source=url)))
 except Exception as e:print(t,e)
