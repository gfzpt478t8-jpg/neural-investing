from samples import *
import numpy as np
from scipy.stats import rankdata
from collections import defaultdict
def main():
 d=read('results');data=json.load(gzip.open('weights.json.gz'));q=read('crosscheck')
 assert sum(t['both']for t in q['years'])==300 and len(q['matched'])==251
 assert sum(abs(x['error'])<=.01 for x in q['matched'])==247
 assert sum(d['coverage'].values())==5545
 marks=read('prices/marks')
 pairs={(int(y),z['ticker']):z['cik']for y,a in read('universe/members').items()for z in a}
 assert len(pairs)==len(marks)==5545 and all(pairs[z['y'],z['ticker']]==z['cik']for z in marks)
 assert all(z.get('pre') or len(z['monthly'])==12 for z in marks)
 for name in ['broad','outside','families','prior','strict','noUtilities','explicit']:
  rows=[r for r in data if r['sample']==name];assert len(rows)==d[name]['n']
  assert len({(r['y'],r['cik'])for r in rows})==len(rows)
  for yr in d[name]['annual']:
   a=[r for r in rows if r['y']==yr['year']-1];w=np.array([r['w']for r in a]);f=np.array([r['factor']for r in a])
   assert abs(w.sum())<1.e-10 and abs(abs(w).sum()-2)<1.e-10
   for group in set(r['industry'] for r in a):
    assert abs(sum(r['w']for r in a if r['industry']==group))<1.e-10
   for k in ['cap','mom','m','g','value']:assert abs(w@rankdata([r[k]for r in a])/len(a))<1.e-10
   assert abs(yr['neutral']-w@(f-1)*999/1001)<1.e-10
   q=sorted(a,key=lambda r:(r['net']/r['cap'],r['key']));m=len(q)//3
   assert abs(yr['third']-sum((x['factor']-y['factor'])for x,y in zip(q[:m],q[-m:]))/m*999/1001)<1.e-10
 assert d['broad']['n']==2501 and d['broad']['exits']==111 and d['broad']['stats']['neutral']['lo']<0
 assert d['outside']['stats']['neutral']['avg']<0
 print('Verified formation, sample ledger, exposures and both spreads in 77 sample-years.')
if __name__=='__main__':main()
