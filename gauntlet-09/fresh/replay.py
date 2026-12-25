import os,gzip,json,math
from pathlib import Path
from collections import Counter,defaultdict
from datetime import date
P=Path(__file__).parent.resolve()
def load(n):return json.load(gzip.open(P/(n+'.json.gz')))
def days(a,b):return (date.fromisoformat(a)-date.fromisoformat(b)).days
def recover(q,facts):
 b=q['b'];z=q['z'];ident=b['id'];cut=str(b['y'])+'-12-20';t=z['ticker']
 assert b['cik']==z['cik'] and b['y']==z['y'] and max(b['filed'],z['date'])<=cut
 proof=dict(cik=b['cik'],id=ident,ticker=t,y=b['y'],original=q['reason'])
 def skip(why):return None,proof|dict(reason=why)
 obs=facts.get(b['cik'],{}).get('data',{}).get(ident)
 if not obs:return skip('no facts')
 tags=defaultdict(set)
 for field,end,start,val,filed in obs:
  if max(filed,end)>cut:continue
  if field.startswith('Entity'):
   if days(end,b['end'])< -18:continue
  elif abs(days(end,b['end']))>18:continue
  if start and abs(days(end,start)-91*b['quarters'])>18:continue
  tags[field].add(val/1e6)
 def select(*fields):
  return next(([k]for k in fields if len(tags[k])==1),[])
 def amt(keys):return sum(next(iter(tags[k])) for k in keys) if keys else None
 h,d,scope=b['cash'],b['debt'],b['debtScope']
 if h is None:
  basis=select('CashCashEquivalentsAndShortTermInvestments')
  if not basis:
   basis=select('CashAndCashEquivalentsAtCarryingValue')
   if basis:basis+=select('ShortTermInvestments','MarketableSecuritiesCurrent')
  h=amt(basis);proof['cashTags']=basis
 if d is None:
  sh=select('ShortTermBorrowings','ShortTermDebtCurrent','CommercialPaper')
  due=select('LongTermDebtAndCapitalLeaseObligationsCurrent','LongTermDebtCurrent')
  curr=select('DebtCurrent') or due+sh
  long=select('LongTermDebtAndCapitalLeaseObligationsNoncurrent','LongTermDebtNoncurrent')
  comb=select('LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities','LongTermDebt')
  total=select('DebtAndCapitalLeaseObligations','DebtLongtermAndShorttermCombinedAmount')
  if total:basis,scope=total,'total'
  elif long and (due or 'DebtCurrent'in curr):basis,scope=long+curr,'both'
  elif comb:basis,scope=comb+sh,'longInclCurrent'
  elif long:basis,scope=long+curr,'maturitiesUnclear'
  else:basis=[]
  d=amt(basis);proof['debtTags']=basis
 if h is None or d is None or min(h,d)<0 or not b['assets'] or b['assets']<=0:return skip('balance')
 count=select('EntityCommonStockSharesOutstanding','CommonStockSharesOutstanding')
 wgt=select('WeightedAverageNumberOfSharesOutstandingBasic','WeightedAverageNumberOfShareOutstandingBasicAndDiluted')
 n=amt(count);w=amt(wgt);proof.update(reported=n,weighted=w)
 if t in {'CCL','CMCSA','TSN','UPS','HSY','F','DELL','BHGE'}:
  if not w:return skip('class')
  n=w;count=wgt
 elif n and w and not .8<=n/w<=1.2:
  return skip('conflict')
 elif not n:n=w;count=wgt
 if not n or n<=0:return skip('shares')
 split=math.prod(s for j,s in z['interim'] if j>b['filed'] and (s>=1.5 or s<=.6667))
 cap=n*split*z['spot']
 if not 500<=cap<=5e6:return skip('scale')
 assert abs(math.prod(z['monthly'])-z['factor'])<1e-8
 proof.update(basis=count[0],shares=n,split=split,reason='used')
 r={k:z[k]for k in 'ticker cik y label date mom entry stop exit factor monthly'.split()}
 return r|dict(industry=b['industry'],cap=cap,net=d-h,cash=h,debt=d,id=ident,scope=scope,strict=scope in ('total','both','longInclCurrent')and count!=wgt),proof
def run():
 a=load('candidates');f=load('facts');rows=[];audit=[]
 for q in a:
  r,p=recover(q,f);audit.append(p)
  if r:rows.append(r)
 assert len({(r['y'],r['cik'])for r in rows})==len(rows)
 for n,data in [('audit',audit),('rows',rows)]:
  path=P/(n+'.json');tmp=path.with_suffix('.tmp')
  tmp.write_text(json.dumps(data,sort_keys=True,allow_nan=False,separators=(',',':')))
  tmp.replace(path)
 print(len(f),len(rows),Counter(r['reason'] for r in audit))
 print(Counter(r['ticker']for r in rows))
if __name__=='__main__':run()
