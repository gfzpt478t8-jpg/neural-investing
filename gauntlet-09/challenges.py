from test09 import arrays,res,stats,C,fit,factors,path
from inputs import get,save
from scipy.stats import rankdata
import numpy as np,sys
def diagnostic(data):
 a=[r for r in data if r['realM']!=None]
 def yearMean(fn):return stats([np.mean([fn(r)for r in a if r['y']==y])for y in sorted(set(r['y']for r in a))])
 b=[x for x in a if x['realB']!=None];nonneg=[x for x in b if x['needB']>=0]
 return dict(below=yearMean(lambda r:r['realM']<r['need']),allGrowth=yearMean(lambda r:abs(r['realG']-r['G'])),carryGrowth=yearMean(lambda r:abs(r['realG']-r['g'])),
  constant5=yearMean(lambda r:abs(r['realG']-.05)),capped=yearMean(lambda r:min(.1,abs(r['m']-r['realM']))-min(.1,abs(r['M']-r['realM']))),
  nB=len(b),nPositive=len(nonneg),medianB=np.median([r['needB']for r in b]),actualB=np.median([r['realB']for r in b]),
  high=sum(r['need']>1 for r in a),medH=np.median([r['need']for r in a]),medM=np.median([r['realM']for r in a]))
def run():
 data=get('audit.json.gz');out={};weights=[]
 for k in ('hedge','growth','primary'):
  annual=[];series=[]
  for y in range(2014,2025):
   a=[r for r in data if r['y']==y and (k=='hedge' or not r['virgin']) and (k!='growth' or r['needG']!=None)]
   _,ind,z=arrays(a);X=np.column_stack([ind,z]);mask=np.array([r['virgin'] or k!='hedge' for r in a])
   def build(v):
    t=np.zeros(len(a));t[mask]=(rankdata(np.array(v)[mask])-(sum(mask)+1)/2)/sum(mask)
    return res(t,X)
   if k=='growth':
    w=build([r['G']-r['needG']for r in a]);b=build([r['g']-r['needG']for r in a])
   else:
    w=build([r['gap']for r in a]);b=build([r['naive']for r in a])
   f=np.array([r['factor']for r in a]);p=path(a,w);series.extend(p)
   ann=dict(year=y+1,n=len(a),observed=mask.sum(),gap=w@f*C,naive=b@f*C,delta=(w-b)@f*C,share=abs(w[mask]).sum()/2,
       exposure=max(abs(w@X)),charges=w@f-.001*(2+abs(w)@f),df=len(a)-np.linalg.matrix_rank(X))
   annual.append(ann)
   for i,r in enumerate(a):weights.append([k,y,r['cik'],w[i],b[i]])
   if k=='primary':assert max(abs(w-[r['weight']for r in a]))<1e-10
  out[k]=dict(annual=annual,stats={j:stats([r[j]for r in annual]) for j in ('gap','naive','delta','share','charges')},exposure=max(r['exposure']for r in annual))
  if '--factors' in sys.argv:out[k]['fit']=fit(np.array(series),factors())
  else:out[k]['fit']=get('checks.json')[k]['fit']
 for k,flag in [('main',False),('fresh',True)]:out[k]=diagnostic([r for r in data if r['virgin']==flag])
 save('checks.json',out);save('extra_weights.json.gz',weights)
if __name__=='__main__':run()
