"""Reconcile prior autumn FormThirteen filings and financeapis.dev from G11."""
from inputs import get,save,sys,Path
from collections import defaultdict
def longs(d):
 amounts=defaultdict(int)
 for h in d['holdings']:
  if not h.get('putCall')and h['sshPrnamtType']=='SH':amounts[h['cusip']]+=h['value']
 return {k:x for k,x in amounts.items()if x>0}
if __name__=='__main__':
 root=Path(sys.argv[1])
 lookup=get(root/'gauntlet-09/cusips.json')
 context={}
 for year in range(2014,2025):
  a,b=[get(root/f'gauntlet-11/api/{prefix}{year}.json')for prefix in ['form','viking']]
  docs=a['provenance']['q2Filings']
  if len(docs)!=1:continue
  assert docs==b['provenance']['filings'] and docs[0]['filedDate']<=str(year)+'-12-20'
  v=longs(a)
  assert v==longs(b)
  context[str(year+1)]=dict(source=docs[0]['accession'],filed=docs[0]['filedDate'],top=[lookup[x]for x in sorted(v,key=lambda x:(-v[x],x))[:20]])
 save('positions.json',context)
