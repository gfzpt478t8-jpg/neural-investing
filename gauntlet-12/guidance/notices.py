"""Look for other SEC Regulation FD disclosures of quantitative guidance."""
from pull import Path,CACHE,FIRMS,read,ThreadPoolExecutor,json,html,re
def lookup(y):
 raw=read(y['url'])
 if not raw:return
 text=[]
 for d in raw.split(b'<DOCUMENT>'):
  typ=re.search(b'<TYPE>([^\\r\\n]+)',d[:200])
  if typ and typ.group(1).upper().startswith((b'8-K',b'EX-99')):
   body=d.split(b'<TEXT>')[-1].split(b'</TEXT>')[0]
   txt=' '.join(html.fromstring(body.decode('utf-8','replace')).itertext())
   text.append(' '.join(txt.replace('\xa0',' ').replace('−','-').split()))
 (CACHE/(y['accession']+'.notice')).write_text(' '.join(text))
if __name__=='__main__':
 notices=[]
 for ticker,c in FIRMS.items():
  for p in CACHE.glob(f'CIK{c:010d}*.json'):
   r=json.loads(p.read_bytes())
   if 'filings' in r:r=r['filings']['recent']
   for i,t in enumerate(r['items']):
    d=r['filingDate'][i]
    if r['form'][i]!='8-K' or not '2013-10'<=d<='2025-12-31' or '2.02'in t or '7.01'not in t:continue
    a=r['accessionNumber'][i]
    url=f"https://www.sec.gov/Archives/edgar/data/{c}/{a.replace('-','')}/{a}.txt"
    notices.append(dict(ticker=ticker,filed=d,accession=a,url=url))
 print(len(notices),flush=True)
 (CACHE/'regfd.json').write_text(json.dumps(notices))
 with ThreadPoolExecutor(12)as pool:list(pool.map(lookup,notices))
 # Reviewed Item 7.01 filings with new information on current-quarter consolidated sales.
 flagged={'NVDA':['2021-04-12'],'TXN':['2013-12-09'],
          'INTC':['2014-06-12','2015-03-12','2016-09-16','2024-05-08'],
          'MU':['2020-05-27','2020-12-01','2021-03-03','2022-08-09','2023-11-28','2025-08-11']}
 hits=[x for x in notices if x['filed']in flagged.get(x['ticker'],[])]
 assert len(hits)==12
 (Path(__file__).parent/'notices.json').write_text(json.dumps(sorted(hits,key=lambda x:x['filed']),sort_keys=True,indent=2)+'\n')
