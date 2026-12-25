from labels import *
import math,datetime as dt, gzip
alts=dict(v.split(':')for v in """AA:HWM ABC:COR ACE:CB ACT:AGN ADS:BFH ANTM:ELV ARNC:HWM BBT:TFC BHGE:BKR BHI:BKR BK:BNY BLL:BALL CBG:CBRE CBS:SKYD CDAY:DAY COG:CTRA COH:TPR CSC:DXC CTL:LUMN DISCA:WBD DLPH:APTV DPS:KDP DWDP:DD EQR:VMRK FB:META FBHS:FBIN FI:FISV FLT:CPAY GCI:TGNA GPS:GAP HCN:WELL HCP:DOC HFC:DINO HRS:LHX IR:TT JEC:J KORS:CPRI LB:BBWI LUK:JEF MHFI:SPGI MMC:MRSH MYL:VTRS NLOK:GEN NU:ES PARA:SKYD PCLN:BKNG PEAK:DOC PKI:RVTY PX:LIN RE:EG SYMC:GEN TMK:GL TSO:ANDV TYC:JCI UA:UAA UTX:RTX VIAC:SKYD WAG:WBA WLTW:WTW WYN:WYND YHOO:AABA ZMH:ZBH""".split())
def resolve(y):
 u=days(y);res={}
 for x in mem[str(y)]:
  t=x['ticker'];a=base(t)
  v=[k for k,end in u if base(k)==a]
  if len(v)>1:v=[k for k in v if k!=a]
  if not v:v=[k for k,end in u if base(k)==alts.get(a) and (k==base(k) or a not in ['ACE','ACT','TYC'])]
  if len(v)!=1: print('missing',y,t);continue
  label=v[0]
  assert label not in res,(label,t)
  res[label]=x|dict(end=str(dict(u)[label]))
  if t=='XEC' and int(y)==2019:res[label]['end']='2020-03-03'
 return res
def scan():
 import hashlib
 for f in ['prices','membership_intervals']:
  print(f,hashlib.file_digest(open('/tmp/'+f+'.pq','rb'),'sha256').hexdigest())
 book=defaultdict(dict);splits=defaultdict(list)
 # Only the required marks and split events.
 for t,j,c,adj,s,src in d.execute("""select ticker,cast(date as date),close,adj_close,stock_splits,source from p
 where date>='2013-12-01' and (day(date)>=16 or stock_splits not in (0,1) or
 exists(select 1 from iv where iv.ticker=p.ticker and p.date>iv.end-interval '10 days' and p.date<iv.end))""").fetchall():
  if s and s!=1:splits[t].append((j,s))
  if adj and adj>0:book[t][j]=(c,adj,src)
 idx=sorted(book['SPY'] if 'SPY' in book else book['AAPL'])
 def last(y,m,day=31):
  return max(v for v in idx if v.year==y and v.month==m and v.day<=day)
 output=[]
 for y in range(2014,2025):
  cutoff=last(y,12,20);entry=last(y,12);mom1=last(y-1,12);mom2=last(y,11)
  dates=[last(y+1,m)for m in range(1,13)]
  for t,x in resolve(y).items():
   rec=x|dict(y=y,label=t);output.append(rec);b=book[t]
   end=dt.date.fromisoformat(x['end']) if x['end']!='None' else dt.date.max
   if end<=entry:rec.update(pre=True);continue
   if cutoff not in b or entry not in b: assert t=='BCR-201712' and y==2017;rec.update(pre=True);continue
   c,adj,src=b[cutoff]
   mult=math.prod(s for j,s in splits[t]if j>cutoff)if src=='yahoo' else 1.
   spot=c*mult
   mom=b[mom2][1]/b[mom1][1]-1 if mom1 in b and mom2 in b else None
   stop=max(j for j in b if j<end and j<=dates[-1])
   if end>dates[-1] and stop!=dates[-1]:print('early',y,t,stop,end)
   elif end<=dates[-1] and (end-stop).days>5:print('gap',t,y,stop,end)
   path=[entry]+[min(j,stop)for j in dates]
   path=[j if j in b else max(k for k in b if k<=j) for j in path]
   monthly=[b[j][1]/b[i][1] for i,j in zip(path,path[1:])]
   rec.update(spot=spot,date=str(cutoff),source=src,entry=str(entry),entryPrice=b[entry][0]*(math.prod(s for j,s in splits[t] if j>entry) if b[entry][2]=='yahoo' else 1.),mom=mom,stop=str(stop),exit=stop<dates[-1],factor=b[stop][1]/b[entry][1],monthly=monthly,
   interim=[[str(j),s] for j,s in splits[t] if dt.date(y,6,1)<j<=cutoff])
 with gzip.open('prices/marks.json.gz','wt')as f:json.dump(output,f,allow_nan=False)
if __name__=='__main__':scan()
