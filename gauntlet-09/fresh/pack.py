from pull import *
def pack():
 keys={(x['y'],x['cik'])for x in target}
 panel={ (x['y'],x['cik']):x for x in load(G/'capital/panel.json.gz') if (x['y'],x['cik'])in keys}
 marks={ (x['y'],x['ticker']):x for x in load(G/'prices/marks.json.gz')if (x['y'],x['cik'])in keys}
 result=[dict(reason=x['reason'],b=panel[x['y'],x['cik']],z=marks[x['y'],x['ticker']]) for x in target]
 save('candidates.json.gz',result)
if __name__=='__main__':pack()
def facts():
 out={}
 for r in load('candidates.json.gz'):
  b=r['b'];c=b['cik'];k=b['id'];p=tmp/(c+'.gz')
  if not p.exists():continue
  f=load(p)
  out.setdefault(c,dict(url=f['url'],hash=f['hash'],data={}))['data'][k]=f['data'].get(k,[])
 save('facts.json.gz',out)
if __name__=='__main__':facts()
