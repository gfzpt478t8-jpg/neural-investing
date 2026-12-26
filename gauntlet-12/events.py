from collections import defaultdict,Counter
from datetime import date
from inputs import get,save,Path
D=date.fromisoformat
sign=lambda v:int(v>0)-int(v<0)

def seasonal():
 companies={(r['cik'],r['y']+1):r['label']for r in get('universe.json.gz')}
 seen=set()
 for ci,data in get('quarterly.json.gz').items():
  filings=defaultdict(lambda:defaultdict(lambda:defaultdict(set)))
  for acc,d,start,end,tag,v in data['facts']:
   filings[d,acc][end][tag].add(v)
  for (d,acc),by in sorted(filings.items()):
   t=companies.get((ci,int(d[:4])))
   if not t:continue
   end=max(by)
   if (ci,end)in seen or not 1<=(D(d)-D(end)).days<=100:continue
   seen.add((ci,end))
   prior=[k for k in by if 345<=(D(end)-D(k)).days<=385]
   if len(prior)!=1:continue
   def numbers(day):
    tags=by[day];eps=tags['EarningsPerShareDiluted']
    rev=set.union(*(tags[k] for k in ('RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet','Revenues')))
    return [next(iter(eps)),next(iter(rev))]if len(eps)==len(rev)==1 and min(rev)>0 else None
   cur,old=numbers(end),numbers(prior[0])
   if not cur or not old:continue
   a,b=[sign(x-y)for x,y in zip(cur,old)]
   yield dict(t=t,d=d,s=a if a==b else 0,beat=a,source=acc,end=end,actual=cur,base=old,ci=ci)

def news(key):
 groups=defaultdict(list)
 for r in get('analysts/'+key+('.json' if key=='revisions'else '.json.gz')):groups[r['ticker'],r['date']].append(r)
 for (ticker,d),rows in sorted(groups.items()):
  votes=set(r['direction'] for r in rows)
  if len(votes)!=1:continue
  yield dict(t=ticker,d=d,s=votes.pop(),source=[r['source']for r in rows])

def guidance():
 for r in get('guidance/pairs.json'):
  d=max(r['filed'],r['date'])
  if not '2015'<=d<'2026' or r['forecast_filed']>=r['date']:continue
  if None in [r['high'],r['low']]:continue
  assert r['low']<=r['mid']<=r['high']
  yield dict(t=r['ticker'],d=d,s=int(r['actual']>r['high'])-int(r['actual']<r['low']),beat=sign(r['actual']-r['mid']),source=r['accession'],warning=bool(r.get('prior_warning')),release=r['date'])

def collect(partial=False):
 out={'quarterly':list(seasonal()),'consensus':[dict(t=t,d=d,s=sign(a-b),base=b,actual=a)for t,d,b,a in get('consensus.json.gz')['data']]}
 for k in ('targets','eps','ratings','revisions','guidance'):
  if partial and not Path('guidance/pairs.json' if k=='guidance' else 'analysts/'+k+('.json' if k=='revisions' else '.json.gz')).exists():continue
  out[k]=list(guidance() if k=='guidance' else news(k))
 for k,events in out.items():
  assert len({(e['t'],e['d'])for e in events})==len(events)
  print(k,len(events),Counter(e['s']for e in events))
  by=defaultdict(list)
  for e in events:by[e['t']].append(e)
  for group in by.values():
   group.sort(key=lambda e:e['d'])
   for a,b in zip(group,group[1:]):
    if k in ['quarterly','consensus','guidance']and 60<=(D(b['d'])-D(a['d'])).days<=125:
     a['next']=int(b.get('beat',b['s'])>0)
 return out
if __name__=='__main__':save('events.json.gz',collect())
