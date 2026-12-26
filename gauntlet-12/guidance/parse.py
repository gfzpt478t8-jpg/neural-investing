"""Parse numeric extracts from pull.py's SEC cache. Example: python parse.py <cache>"""
from pathlib import Path
import re,sys,json,hashlib
CACHE=Path(sys.argv[1])
HERE=Path(__file__).resolve().parent
warnings={'NVDA':['2019-01-28','2022-08-08'],'AMD':['2015-07-06','2022-10-06'],'INTC':['2021-01-12'],'TXN':['2018-07-17']}
def search(s,pat):
 m=re.search(pat,s,re.I)
 return [float(v.replace(',','')) for v in m.groups()] if m else []
def parse(t,s):
 pat={'NVDA':r'\bRevenue','AMD':'Net revenue','INTC':'Net revenue','QCOM':'Total revenues','TXN':'Revenue','MU':'(?:Revenue|Net sales)'}[t]
 a=search(s,pat+r' \$? *(\d{1,3}(?:,\d{3})*(?:\.\d+)?) (?=\$? *\d)')
 v=a[0] if a else None
 if t=='NVDA':
  exact=search(s,r'\bRevenue \$ ?(\d,\d{3},\d{3}) \$')
  if exact:v=exact[0]/1000
 if v and v>=100000:v/=1000
 def bounds(lo,hi):return (v,round(lo,6),round(hi,6))
 def center(m,d):return bounds(m-d,m+d)
 if t=='NVDA':
  g=search(s,r'Revenue is expected to be \$ ?([\d.]+) billion,? plus or minus (?:two|2) ?(?:%|percent)')
  if g:return center(1000*g[0],20*g[0])
 if t=='AMD':
  g=search(s,r'expects revenue to be approximately \$([\d.]+) billion, plus or minus \$(\d+) million')
  if g:return center(1000*g[0],g[1])
  for word,sign in [('increase',1),('decrease',-1)]:
   g=search(s,r'expects revenue to '+word+r' (?:approximately )?(\d+) percent(?: sequentially)?, plus or minus (\d+) percent')
   if g and v:return center(v*(1+sign*g[0]/100),v*g[1]/100)
 if t=='INTC':
  g=search(s,r'Revenue:? \$([\d.]+) billion(?: \$[\d.]+ billion ?\^?)?(?: *, *plus or minus| \+/-) \$?(\d+) million')
  if g and g[0]<30:return center(1000*g[0],g[1])
  g=search(s,r'Revenue \$([\d.]+)[-–]([\d.]+) billion')
  if g and g[0]<30:return bounds(1000*g[0],1000*g[1])
 if t=='QCOM':
  g=search(s,r'(?<!QCT )(?<!QTL )Revenues (?:\$[\d.]+ ?B )?\$([\d.]+)B [-–] \$([\d.]+)B')
  if g:return bounds(1000*g[0],1000*g[1])
 if t=='TXN':
  g=search(s,r'Revenue(?: in the range of|:) \$([\d.]+)(?: billion)? (?:to|–) \$?([\d.]+) billion')
  if g:return bounds(1000*g[0],1000*g[1])
 if t=='MU':
  g=search(s,r'Outlook Revenue \$([\d.]+) billion ± \$(\d+) million')
  if g:return center(1000*g[0],g[1])
  g=search(s,r'Outlook Revenue \$([\d.]+) billion - \$([\d.]+) billion')
  if g:return bounds(1000*g[0],1000*g[1])
 return (v,None,None)
def obs(x):
 a=x['accession'];t=x['ticker'];d=x['date']
 x['sha256']=hashlib.sha256((CACHE/(a+'.txt')).read_bytes()).hexdigest()
 x['report_date']=d;x['date']=x['filed']
 if d in warnings.get(t,[]):return dict(x,status='prior disclosure')
 name,s=json.loads((CACHE/(a+'.json')).read_text())[0]
 x['exhibit']=name
 if s.startswith('CFO Commentary Q3 2013'):return dict(x,status='duplicate')
 if d=='2018-02-27' and t=='AMD':return dict(x,status='accounting update')
 v,lo,hi=parse(t,s)
 if t=='NVDA' and d=='2014-05-08':return dict(x,low=lo,high=hi,status='guidance only')
 if t=='AMD' and d=='2022-04-29':x['incomparable']='Xilinx acquisition'
 if t=='NVDA'and d=='2014-05-06':
  name,body=json.loads((CACHE/(a+'.json')).read_text())[1]
  v=parse(t,body)[0]
  x['exhibit']=name
 return dict(x,actual=v,low=lo,high=hi,status='quarter')
rows=[obs(x)for x in json.loads((CACHE/'index.json').read_text())]
(HERE/'extract.json').write_text(json.dumps(rows,sort_keys=True,separators=(',',':'))+'\n')
