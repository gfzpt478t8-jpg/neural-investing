"""Verify CUSIP totals against both providers."""
from replay import *
for y in ['2017','2018','2019','2021','2022']:
 d=read('form2017'if y=='2017'else'../api/'+y)
 f=d['provenance']['q2Filings'if y=='2017'else'filings']
 assert len(f)==1 and f[0]['accession']==fo[y]['filing']['accession']
 groups={}
 for p in d['holdings']:
    if p.get('putCall')or p['sshPrnamtType']!='SH'or min(p['value'],p['sshPrnamt'])<=0:continue
    b=groups.setdefault(p['cusip'],[0,0]);b[0]+=p['value'];b[1]+=p['sshPrnamt']
 assert groups=={p[0]:p[3:]for p in fo[y]['rows']}
 print(y,len(groups),'CUSIP matches')
a=read('audit')
for k in sorted({k for d in a.values() for k in d}):
 x=[abs(d[k])for d in a.values()if k in d]
 print(k,len(x),max(x))
 assert max(x)<=(1 if 'bp'in k else .02)
