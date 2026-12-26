"""Rebuild numeric earnings labels using columns of the original unscreened earnings file."""
from inputs import get,save,sys,Path
import hashlib,csv,math
from collections import defaultdict
path=Path(sys.argv[1])
raw=path.read_bytes()
assert hashlib.sha256(raw).hexdigest()=='eed20c55f084927b4f8bb9f43a045dadd6793ba73fc6bde9d9114026d13e7084'
tickers={r['ticker']for r in get('universe.json.gz') if r['label']==r['ticker']}
data=defaultdict(list)
for r in csv.DictReader(path.open()):
 t,d=r['ticker'],r['earnings_date']
 if t not in tickers or d>='2026-07-01':continue
 try: e,v=map(float,(r['eps_estimate'],r['eps_actual']))
 except ValueError:continue
 if math.isfinite(e+v):data[t].append([d,e,v])
assert all(len(p)==len(set(d for d,*_ in p))for p in data.values())
save('earnings.json.gz',{t:sorted(p)for t,p in data.items()})
