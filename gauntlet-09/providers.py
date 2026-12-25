from inputs import get,save
from collections import defaultdict
def check():
 out={};names={}
 for y in range(2014,2025):
  f,b,t=[get(f'api/{k}{y}.json') for k in ('form','viking','rate')]
  assert t['asOf']==f'{y}-12-20'
  v=t['observations'][-1];assert v['date']<=t['asOf']
  a=f['provenance']['q2Filings']
  assert {x['accession']for x in a}=={x['accession']for x in b['provenance']['filings']}
  rec=dict(rate=v['value']*.01,asOf=t['asOf'],date=v['date'],matched=0,held=[],accessions=[x['accession']for x in a]);out[y]=rec
  if len(a)>1 or a[0]['filedDate']>t['asOf']:continue
  def agg(q):
   d=defaultdict(lambda:[0,0])
   for x in q['holdings']:
    if x['sshPrnamtType']!='SH' or x.get('putCall') or min(x['value'],x['sshPrnamt'])<=0:continue
    k=x['cusip'];d[k][0]+=x['value'];d[k][1]+=x['sshPrnamt']
   return d
  d=agg(f);assert d==agg(b)
  rec.update(matched=len(d),filed=a[0]['filedDate'])
  for k in sorted(d,key=lambda k:(-d[k][0],k))[:20]:
   names[k]=next(x['nameOfIssuer']for x in f['holdings']if x['cusip']==k)
   rec['held'].append(k)
 save('feeds.json',{str(k):v for k,v in out.items()})
 print(sum(x['matched'] for x in out.values()),len(names))
 return names
if __name__=='__main__':print(' '.join(t+'='+n[:10] for t,n in sorted(check().items())))
