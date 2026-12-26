"""Regenerate compact returns and lagged market features from historical files."""
from inputs import get,save,Path,sys
from bisect import bisect_left
from collections import defaultdict,Counter
import duckdb,numpy as np,hashlib
folder=Path(sys.argv[1])
db=duckdb.connect(config={'threads':3})
source={}
for n in ['membership_intervals','prices']:
 f=folder/(n+'.parquet')
 db.read_parquet(str(f)).create_view(n)
 source[n]=hashlib.sha256(f.read_bytes()).hexdigest()
members=defaultdict(list)
for t,b,e in db.sql('select ticker,start,"end" from membership_intervals').fetchall():
 members[t].append((str(b.date()),str(e.date())if e else '9999'))
df=db.sql("""select ticker,cast(date as date) as d,adj_close from prices
 where date>='2014-06-01' and date<='2026-12-18' and adj_close>0 and coalesce(volume,1)>0 and source not like 'carried%'""").df()
px=df.pivot(index='d',columns='ticker',values='adj_close').dropna(subset=['SPY'])
dates=px.index.strftime('%Y-%m-%d').tolist()
qdates=[f'{y}-{m:02d}-01'for y in range(2015,2027)for m in (1,4,7,10)]
prices={name:col.to_numpy()for name,col in px.items()}
book=get('universe.json.gz')
ledger={};excluded=Counter()
for n,d in enumerate(qdates):
 y=int(d[:4])
 i=bisect_left(dates,d);j=bisect_left(dates,qdates[n+1])if n+1<len(qdates)else len(dates)-1
 group={}
 for a in book:
  t=a['label']
  if a['y']!=min(y-1,2024):continue
  stop=next((e for b,e in members[t] if b<=dates[i-1]<e and dates[i]<e),None)
  if not stop:
   excluded['notMember']+=1;continue
  if t not in prices or not np.isfinite(prices[t][i]):
   excluded['noEntry']+=1;continue
  arr=prices[t]
  k=min(j,bisect_left(dates,stop)-1)
  last=k
  while last>i and not np.isfinite(arr[last]):last-=1
  past=arr[i-64:i]
  mom=past[-1]/past[0]-1 if np.isfinite(past).all()else None
  assert t not in group
  group[t]=dict(ret=arr[last]/arr[i]-1,mark=dates[last],left=k!=j,missing=k!=last,mom=mom)
 ledger[d]=dict(enter=dates[i],exit=dates[j],members=group,spy=prices['SPY'][j]/prices['SPY'][i]-1)
save('prices.json.gz',dict(source=source,ledger=ledger,excluded=dict(excluded)))
print('market coverage',excluded,sum(len(x['members'])for x in ledger.values()))
