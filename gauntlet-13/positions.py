"""Reconcile long equity positions. Use the original SEC table where a provider includes later amendments."""
from inputs import get,save,sys,Path
import re,hashlib
from collections import Counter
from forms import quarter
def long_positions(d):
 a=Counter()
 for h in d['holdings']:
  if h.get('putCall') or h['sshPrnamtType']!='SH':continue
  if h['sshPrnamt']>0:a[h['cusip']]+=h['value']
 return dict(a)
def build(base):
 book={}
 for i in range(2014*4+2,2026*4+2):
  q=quarter(i)
  a=get(base/'finance13'/(q+'.json'));b=get(base/'forms13'/(q+'.json'))
  docs=a['provenance']['filings']
  assert docs==b['provenance']['q2Filings']
  p=long_positions(a);v=long_positions(b)
  assert p==v,(q,len(p),len(v))
  r=docs[0]
  assert r['form']=='13F-HR'
  record=dict(filed=r['filedDate'],id=r['accession'],checked=len(p),amended=len(docs)>1)
  if len(docs)>1:
   raw=(base/'orig13'/(q+'.txt')).read_bytes()
   assert r['accession'].encode() in raw
   record['original_sha256']=hashlib.sha256(raw).hexdigest()
   record['url']='https://www.sec.gov/Archives/edgar/data/1103804/'+r['accession'].replace('-','')+'/'+r['accession']+'.txt'
   p=Counter()
   for table in re.findall(r'<infoTable>(.*?)</infoTable>',raw.decode(),re.S):
    if '<putCall>' in table or '<sshPrnamtType>SH<' not in table:continue
    key=re.search(r'<cusip>([^<]+)',table)[1]
    p[key]+=int(re.search(r'<value>([0-9]+)',table)[1])*1000
   assert len(p)>50
  book[q]=dict(record,values=p)
 save('holdings.json.gz',book)
 print('filings',len(book),'matched',sum(x['checked']for x in book.values()))
def weights(book,links):
 w={}
 for k,h in book.items():
  funds=Counter()
  for c,v in h['values'].items():
   if c in links:funds[links[c]]+=v
  w[h['filed']]={t:q/sum(h['values'].values()) for t,q in funds.items()}
 return w
if __name__=='__main__':build(Path(sys.argv[1]))
