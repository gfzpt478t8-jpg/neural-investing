from inputs import get,save,Path
from collections import Counter
def shares(doc,k):
 c=Counter()
 for h in doc['holdings']:
  if not h.get('putCall') and h['sshPrnamtType']=='SH':c[h['cusip']]+=h[k]
 return c

def reconcile():
 sales=[];stats={}
 for y in range(2014,2025):
  a,b,d=[get('api/'+f+str(y)+'.json')for f in ['q2_','viking','form']]
  pair=[x['provenance']['filings'] for x in (a,b)]
  clean=y!=2021 and all(len(p)==1 and p[0]['form']=='13F-HR' and p[0]['filedDate']<=f'{y}-12-20' and p==d['provenance'][k] for p,k in zip(pair,['q1Filings','q2Filings']))
  x,z,c,delta=shares(a,'sshPrnamt'),shares(b,'sshPrnamt'),shares(d,'sshPrnamt'),shares(d,'deltaShares')
  names={r['cusip']:r['nameOfIssuer']for r in a['holdings']}
  diff=[k for k in sorted(set(x)|set(z)|set(c))if c[k]!=z[k] or z[k]-x[k]!=delta[k]]
  sold=[k for k in sorted(x) if x[k]>0 and z[k]==0 and k not in diff]
  stats[y]=dict(clean=clean,diff=diff,count=len(set(x)|set(z)|set(c)),sold=len(sold),filings=pair)
  if clean:
   for k in sold:sales.append(dict(y=y,cusip=k,name=names[k],shares=x[k]))
 return stats,sales
if __name__=='__main__':
 stats,sales=reconcile()
 save('sales.json',dict(stats=stats,sales=sales))
