"""Rebuild matched prices with python market.py CACHE containing the two upstream parquet files."""
from inputs import get,save,sys,Path
import duckdb,numpy as np,hashlib
from bisect import bisect_left,bisect_right
from scipy.stats import rankdata
from collections import defaultdict,Counter
from events import collect
def build(cache,partial=False):
 events=collect(partial)
 sources={}
 db=duckdb.connect(config={'threads':3})
 for name in ['prices','membership_intervals']:
  filename=name+'.parquet';f=cache/filename
  sources[filename]=dict(url='https://github.com/Johnbrick123/sp500-data/releases/download/data/'+filename,sha256=hashlib.sha256(f.read_bytes()).hexdigest())
  db.read_parquet(str(f)).create_view(name)
 members=[(t,str(a.date()),str(b.date())if b else '9999')for t,a,b in db.sql('select ticker,start,"end" from membership_intervals').fetchall()]
 df=db.sql("""select ticker,cast(date as date) as d,adj_close from prices
 where date>='2011-06-01' and date<'2026-06-01' and adj_close>0 and coalesce(volume,1)>0 and source not like 'carried%'""").df()
 px=df.pivot(index='d',columns='ticker',values='adj_close').dropna(subset=['SPY'])
 dates=px.index.strftime('%Y-%m-%d').tolist()
 labels=list(px.columns);idx={t:i for i,t in enumerate(labels)}
 series=px.to_numpy().T.copy()
 by=defaultdict(set)
 for rows in events.values():
  for r in rows:by[r['d']].add(r['t'])
 ledger={};counts=Counter()
 for day,stocks in sorted(by.items()):
  i=bisect_left(dates,day)-1;j=bisect_right(dates,day)
  assert i>=63 and j+63<len(dates)
  eligible=sorted({t for t,a,b in members if a<=day<b and t in idx})
  p=series[[idx[t]for t in eligible],i-63:i+1]
  good=np.isfinite(p).all(axis=1)
  elig=np.array(eligible)[good].tolist()
  x=p[good]
  ranks=rankdata(np.stack([x[:,-1]/x[:,0],np.std(x[:,1:]/x[:,:-1],axis=1)]),axis=1)/len(x)
  for t in sorted(stocks):
   if t not in elig:
    counts['membership'if t not in eligible else 'history']+=1
    continue
   diff=((ranks-ranks[:,[elig.index(t)]])**2).sum(axis=0)
   controls=[elig[n]for n in np.argsort(diff,kind='stable')if elig[n]!=t][:5]
   times=[i,j,j+1,j+5,j+21,j+22,j+63]
   subset=series[[idx[q]for q in [t,'SPY']+controls]][:,times]
   if not np.isfinite(subset[0,1]):counts['entry']+=1;continue
   def ret(u,v):
    y=subset[:,v]/subset[:,u]-1
    return [int(round(a*1e7))if np.isfinite(a)else None for a in [y[0],y[1],np.mean(y[2:])]]
   ledger[day+'/'+t]=[j,controls,*[ret(a,b) for a,b in [(0,1),(1,3),(1,4),(1,6),(2,5)]]]
 print(len(ledger),counts)
 save('matched.json.gz',dict(sources=sources,excluded=counts,dates=dates,ledger=ledger,columns=['entry_index','controls','reaction','5','21','63','delay21'],unit='return times 1e7, stock / SPY / mean of 5 controls'))
if __name__=='__main__':build(Path(sys.argv[1]),'--partial'in sys.argv)
