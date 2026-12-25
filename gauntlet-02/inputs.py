"""Rebuild as-filed normalized inputs. USD millions, shares in millions."""
from show import *
from datetime import date
def duration(x):
 return (date.fromisoformat(x['end'])-date.fromisoformat(x['start'])).days+1
def extract(s):
 a=json.load(open(cache/s))['facts']['us-gaap']
 def obs(t):
  return [r for r in a.get(t,{}).get('units',{}).get('USD',[]) if r['form'] in ('10-K','10-Q') and r.get('start') and r['filed']<='2023-12-30' and r['end']>='2018-01-01']
 out={}
 for key,tags1 in [('ebit',['OperatingIncomeLoss']),('sales',['RevenueFromContractWithCustomerExcludingAssessedTax','Revenues','RevenueFromContractWithCustomerIncludingAssessedTax','SalesRevenueNet'])]:
  v={}
  for tag in tags1:
   for r in sorted(obs(tag),key=lambda r:r['filed']):
    if duration(r)<75:continue
    k=r['start']+' '+r['end']
    if k not in v or v[k]['filed']>r['filed'] or (s in ('OPEN','ME','CCCS') and '2021-10-01'<=r['filed']<='2021-12-30' and v[k]['filed']<r['filed']):
     v[k]={**{k:r[k] for k in ('start','end','filed','accn')},'tag':tag,'value':r['val']/1e6,'days':duration(r)}
  out[key]=list(v.values())
 return out
def pieces(records,cut,end):
 valid=[r for r in records if r['filed']<=cut and r['end']<=end]
 y=max((r for r in valid if r['end']==end),key=lambda r:r['days'])
 p=next(r for r in valid if 360<=(date.fromisoformat(end)-date.fromisoformat(r['end'])).days<=372 and abs(r['days']-y['days'])<=8)
 fy=next((r for r in valid if 350<r['days']<380 and (date.fromisoformat(y['start'])-date.fromisoformat(r['end'])).days==1),None)
 return [fy,y,p]
if __name__=='__main__':
 d={}
 for s in names:
    if s in 'BMBL ML FTCH PDD MNDY GRAB CZOO SHOP BABA SE'.split():continue
    d[s]=extract(s)
    for k in ('sales','ebit'):
     end=max(r['end'] for r in d[s][k] if r['filed']<'2021-12-31')
     a=pieces(d[s][k],'2021-12-30',end)
     print(s,k,end,[(v['value'],v['days']) if v else None for v in a])
 json.dump(d,open('edgar.json','w'),indent=1)
