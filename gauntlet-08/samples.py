import gzip,json,math
from collections import Counter
def read(n):
 return json.load(gzip.open(n+'.json.gz')) if n.endswith(('marks','panel','prior')) else json.load(open(n+'.json'))
def features(x):
 c=x['cap'];a=x['assets'];d=x['debt'];h=x['cash']
 x.update(low=-x['net']/c,gross=-d/c,cashYield=h/c,plain=(h-d)/c,cheap=x['s']/c,
          debtAssets=-d/a if a else None,netAssets=(h-d)/a if a else None,grossSales=-d/x['s'] if x['s'] else None)
 return x
def panels():
 old=read('prior');motion=read('motion/data');new=[];ledger=[];seen=set()
 marks=read('prices/marks')
 book={(r['y'],r['cik']):r for r in read('capital/panel')}
 for r in old:
  k=r['y'],r['cik'];b=book.get(k,{})
  m=motion[f"{k[0]}-{k[1]}"];assert m['ticker']==r['ticker']
  r.update(assets=b.get('assets'),monthly=m['monthly'],mom=m['mom'],exit=False)
  features(r)
 oldids={r['cik']for r in old}
 for z in sorted(marks,key=lambda x:(x['y'],x['ticker'])):
  y,c=z['y'],z['cik'];k=y,c;b=book.get(k)
  log={i:z[i] for i in ('y','ticker','cik','label')};ledger.append(log)
  if not c:log['reason']='unlinked banks';continue
  if 'factor' not in z:log['reason']='pre-entry exit';continue
  if k in seen:log['reason']='other class';continue
  seen.add(k)
  if not b:log['reason']='no filing';continue
  if 60<=int(b['industry'])<=69:log['reason']='financial';continue
  assert max(b['filed'],z['date'])<=str(y)+'-12-20'
  assert math.isclose(math.prod(z['monthly']),z['factor'])
  a,d,h,n,s,ps,e=[b[j]for j in ('assets','debt','cash','shares','sales','prior_sales','ebit')]
  if not a or a<=0 or d==None or h==None or min(d,h)<0:log['reason']='balance sheet';continue
  log.update(assetSignal=-d/a,netAssetSignal=(h-d)/a,factor=z['factor'],exit=z['exit'],industry=b['industry'])
  if not n or n<=0:log['reason']='shares';continue
  # Correct post-filing splits when reported share count predates a split.
  split=math.prod(t for date,t in z['interim'] if date>b['filed'] and (t>=1.5 or t<=.6667))
  cap=n*split*z['spot'];ev=cap+d-h
  if not 500<=cap<=5e6:log['reason']='capitalization';continue
  ok=(s or 0)>0 and (ps or 0)>0 and e!=None and ev>0 and z['mom']!=None
  log['reason']='full' if ok else 'partial'
  net=d-h
  r=z|dict(cap=cap,net=net,debt=d,cash=h,assets=a,s=(s or 0)*4/b['quarters'],key=z['ticker'],
     industry=b['industry'],fresh=c not in oldids,scope=b['debtScope'],strict=b['debtScope']in ('total','both','longInclCurrent')and b['sharesBasis']!='weightedBasic',
     id=b['id'],m=e/s if ok else None,g=s/ps-1 if ok else None,value=e*4/b['quarters']/ev if ok else None,full=ok,split=split)
  new.append(features(r))
 return old,new,ledger
if __name__=='__main__':
 o,b,l=panels();print(Counter(x['reason'] for x in l));print(len(o),len(b),Counter(x['scope']for x in b))
 print('bad cap',[(r['ticker'],r['y'],round(r['cap']))for r in b if r['cap']<900 or r['cap']>4e6][:35])
 print('splits',[(r['ticker'],r['y'],r['split'])for r in b if r['split']!=1][:30])
 q={(r['y'],r['cik']):r for r in o};j=[(r,q[r['y'],r['cik']])for r in b if (r['y'],r['cik']) in q]
 for k in ('cap','spot','factor'):
  u=[(r['ticker'],r['y'],round(r[k]/s[k],3))for r,s in j if abs(r[k]/s[k]-1)>(.1 if k=='cap' else .01)]
  print(k,len(j),len(u),u[:25])
