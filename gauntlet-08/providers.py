from samples import *
import statistics
def main():
 by={(x['y'],x['ticker'].replace('.','-')):x for x in read('prices/marks')}
 tickers='MMM ADP BCR BDX CHH CL DPZ DPS JNJ MCD PEP PM PG SYK V EBAY BCR MSFT WAT IDXX DNKN PYPL SJM EL MAR INTU META MKC ANSS AOS CDK CGNX CHKP EFX IPGP MASI MSCI PAYC SABR VRSK VRSN MELI BF-B CLX CHD FTNT NKE QLYS SBUX TSM XP ZTS GOOGL AMZN G HD ROL WING WNS ADBE AAPL EW IEX MTD OTIS EXPO GGG MA ODD DOCS MEDP TXN'.split()
 rows=[];names={};summary=[]
 for y in range(2014,2025):
  def raw(k):return read('api/'+k+(str(y) if y<2024 else ''))
  a=raw('finance');b=raw('form')
  def agg(o):return {x['cusip']:(x['value'],x['sshPrnamt'])for x in o['holdings'] if x['sshPrnamt']>0 and x['value']>0}
  v=agg(a);n=0
  if 'holdings'in b:
   assert a['provenance']['filings'][0]['accession']==b['provenance']['q2Filings'][0]['accession']
   assert agg(b)==v
   n=len(v)
  summary.append(dict(y=y,both=n,finance=len(v)))
  for k,(price,shares)in v.items():
   t=names.setdefault(k,tickers[len(names)] if k not in names else names[k])
   if y==2018:continue
   if y==2014 and k=='580135101':t='MSFT'
   if y<2022 and t=='META':t='FB'
   x=by.get((y,t))
   if not x or 'entryPrice'not in x:continue
   implied=price/shares*(1000 if y<2022 else 1);error=x['entryPrice']/implied-1
   rows.append(dict(y=y,cusip=k,ticker=t,mark=x['entryPrice'],reported=implied,error=error))
 assert len(names)==len(tickers)
 print(summary,len(rows),[(r['y'],r['ticker'],round(r['error'],3)) for r in rows if abs(r['error'])>.01])
 json.dump(dict(years=summary,matched=rows,tickers=names),open('crosscheck.json','w'),indent=1)
if __name__=='__main__':main()
