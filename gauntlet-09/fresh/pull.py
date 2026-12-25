import os,json,gzip,subprocess,hashlib,time,datetime
from collections import Counter,defaultdict
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).parent.resolve()
os.chdir(P)
G=next(p for p in (P.parents[1]/'g08',P.parents[1]/'gauntlet-08')if p.exists())
def load(p):
 return json.load(gzip.open(p)if str(p).endswith('.gz')else open(p))
def save(p,d):
 Path(p).write_bytes(gzip.compress(json.dumps(d,separators=(',',':'),sort_keys=True).encode(),mtime=0))
blocked=set(load('../identity/blocked.json')['scored'])
annual={x['cik']for x in load('../sec/panel.json.gz')}
target=[x for x in load(G/'ledger.json') if x['reason'] in ('shares','balance sheet')and x['cik']in annual-blocked]
print('Targets',len(target),len(set(x['cik'] for x in target)),flush=True)
cs=sorted(set(x['cik']for x in target),key=lambda c:-sum(x['reason']=='shares' and x['cik']==c for x in target))
tags='EntityCommonStockSharesOutstanding CommonStockSharesOutstanding WeightedAverageNumberOfSharesOutstandingBasic WeightedAverageNumberOfShareOutstandingBasicAndDiluted CashCashEquivalentsAndShortTermInvestments CashCashEquivalentsAtCarryingValue ShortTermInvestments MarketableSecuritiesCurrent DebtCurrent ShortTermBorrowings ShortTermDebtCurrent CommercialPaper LongTermDebtCurrent LongTermDebtNoncurrent LongTermDebt LongTermDebtAndCapitalLeaseObligationsNoncurrent LongTermDebtAndCapitalLeaseObligationsCurrent LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities DebtAndCapitalLeaseObligations DebtLongtermAndShorttermCombinedAmount'.split()
tmp=Path('/tmp/cf09');tmp.mkdir(exist_ok=True)
def fetch(c):
 path=tmp/(c+'.gz')
 if path.exists():return
 url=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(c):010d}.json'
 time.sleep(.5)
 try:
  raw=subprocess.check_output(['curl','-fsSL','--max-time','35','--retry','1',url])
  obj=json.loads(raw)
  assert int(obj['cik'])==int(c)
  d=defaultdict(list)
  for t in tags:
   for row in obj['facts'].get('dei' if t.startswith('Entity')else 'us-gaap',{}).get(t,{}).get('units',{}).get('shares' if 'Share' in t else 'USD',[]):
    if row['form'] not in ('10-Q','10-K') or row['filed'][:4]<'2014' or row['filed']>'2024-12-20':continue
    d[row['accn']].append([t,row['end'],row.get('start'),row['val'],row['filed']])
  save(path,dict(url=url,hash=hashlib.sha256(raw).hexdigest(),data=d))
  print(c,obj['entityName'],len(d),flush=True)
 except Exception as e: print('ERR',c,e,flush=True)
if __name__=='__main__':
 with ThreadPoolExecutor(max_workers=4)as pool:list(pool.map(fetch,cs))
