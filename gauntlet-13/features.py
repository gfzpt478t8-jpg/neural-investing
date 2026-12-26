from inputs import get,save
from collections import defaultdict
from datetime import date
from statistics import mean
from positions import weights
import management,ratings,math
D=date.fromisoformat

def quarters(source):
 out=defaultdict(list)
 for cik,doc in source.items():
  pool=defaultdict(lambda:defaultdict(lambda:defaultdict(set)))
  for acc,d,start,end,tag,v in doc['facts']:
   pool[d,acc][end][tag].add(v)
  seen=set()
  for (d,acc),by in sorted(pool.items()):
   end=max(by)
   if end in seen or not 1<=(D(d)-D(end)).days<=100:continue
   seen.add(end)
   years=[k for k in by if 345<=(D(end)-D(k)).days<=385]
   if len(years)!=1:continue
   def numbers(day):
    tags=by[day];eps=tags['EarningsPerShareDiluted']
    rev=set.union(*(tags[k] for k in ('RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet','Revenues')))
    return [next(iter(eps)),next(iter(rev))]if len(eps)==len(rev)==1 and min(rev)>0 else None
   cur,old=numbers(end),numbers(years[0])
   if not cur or not old:continue
   out[cik].append((d,acc,(cur[0]-old[0])/(.25+abs(old[0])),cur[1]/old[1]-1))
 return out

def history(source,ticker,d,entry,exit):
 series=source.get(ticker,[])
 past=[(k,v>e)for k,e,v in series if k<d][-8:]
 future=[(k,int(v>e))for k,e,v in series if entry<k<exit and k[:4]==d[:4] and (int(k[5:7])-1)//3==(int(d[5:7])-1)//3]
 return past,(future[0] if future else (None,None))

def make():
 book=get('universe.json.gz');prices=get('prices.json.gz')['ledger']
 earnings=get('earnings.json.gz')
 reports=quarters(get('quarterly.json.gz'))
 funds=weights(get('holdings.json.gz'),get('cusips.json'))
 panel=[]
 for d,px in prices.items():
  cutoff=int(d[:4])
  filing=max(s for s in funds if s<d)
  assert (D(d)-D(filing)).days<100
  for a in book:
   t=a['label'];ci=a['cik']
   if a['y']!=min(2024,cutoff-1)or t not in px['members']:continue
   if a['training'] and t in ('VTRS','LIN'):continue
   p=px['members'][t]
   assert a['date']<d<=px['enter']
   hist,(ann,hit)=history(earnings,t if a['ticker']==t else '',d,px['enter'],px['exit'])
   last=next((x for x in reversed(reports[ci])if x[0]<d and (D(d)-D(x[0])).days<=240),None)
   tag=a['ticker']
   match=funds[filing].get(tag,funds[filing].get(t))
   basic=dict(valuation=a['value'],margin=a['m'],leverage=a['low'],size=math.log(a['cap']),momentum=p['mom'],
    epsGrowth=last[2]if last else None,salesGrowth=last[3]if last else None,
    broker=ratings.feature(t,d),guidance=management.feature(t,d),position=match)
   panel.append(dict(t=t,ci=ci,industry=a['industry'],train=a['training'],cut=d,enter=px['enter'],exit=px['exit'],
    fiscal=last[0]if last else None,accession=last[1]if last else None,filing=filing,valuationDate=a['date'],
    n=len(hist),wins=sum(x[1] for x in hist),last=int(hist[-1][1]) if hist else None,lastDate=hist[-1][0]if hist else None,
    x=basic,ann=ann,hit=hit,ret=p['ret'],mark=p['mark'],early=p['left'],missing=p['missing'],spy=px['spy']))
 return panel
if __name__=='__main__':
 data=make()
 save('panel.json.gz',data)
 print('features',len(data))
