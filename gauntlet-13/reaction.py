"""Attribution only. Measure each known announcement's contribution inside the locked holding period."""
from inputs import get,save,sys,Path
from bisect import bisect_left,bisect_right
from statistics import mean
from collections import defaultdict

def extract(folder,groups):
 import duckdb,numpy as np
 db=duckdb.connect(config={'threads':2})
 db.read_parquet(str(folder/'prices.parquet')).create_view('prices')
 df=db.sql("""select ticker,cast(date as date) as d,adj_close from prices
 where date>='2020-12-01' and date<='2026-12-18' and adj_close>0 and coalesce(volume,1)>0 and source not like 'carried%'""").df()
 px=df.pivot(index='d',columns='ticker',values='adj_close').dropna(subset=['SPY'])
 dates=px.index.strftime('%Y-%m-%d').tolist()
 prices={name:col.to_numpy()for name,col in px.items()}
 known={}
 for d,rows in groups.items():
  for r in rows:
   if not r['ann']:continue
   i=bisect_left(dates,r['ann'])-1
   j=bisect_right(dates,r['ann'])
   if not r['enter']<=dates[i]<dates[j]<=r['mark']:continue
   p=prices[r['t']][[dates.index(r['enter']),i,j]]
   if np.isfinite(p).all():known[d+'/'+r['t']]=[dates[i],dates[j],*map(float,p)]
 save('announcementMarks.json.gz',known)

def attribution(groups):
 known=get('announcementMarks.json.gz')
 ledger={}
 for d,rows in groups.items():
  def calc(basket):
   pieces=[]
   for r in basket:
    k=d+'/'+r['t']
    if k not in known:continue
    before,after,start,a,b=known[k]
    assert r['enter']<=before<r['ann']<after<=r['mark']
    pieces.append((b-a)/start)
   event=sum(pieces)/len(basket)
   return dict(n=len(basket),observed=len(pieces),event=event,other=mean(r['ret']for r in basket)-event)
  ledger[d]=dict(all=calc(rows),engine=calc([r for r in rows if r['engineLeg']==1]))
 pre=[r for d,r in ledger.items() if d<'2026']
 out={k:mean(r['engine'][k]-r['all'][k] for r in pre)for k in ('event','other')}
 out['observed']=sum(r['all']['observed'] for r in pre)
 out['long']=sum(r['engine']['observed'] for r in pre)
 print('mean quarterly gross contribution',out)
 save('reaction.json',dict(average=out,ledger=ledger))
if __name__=='__main__':
 groups=get('predictions.json.gz')
 if len(sys.argv)>1:extract(Path(sys.argv[1]),groups)
 attribution(groups)
