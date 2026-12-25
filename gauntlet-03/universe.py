from gather import *
def fromapi(d):
 a=d['filings']
 if len(a)!=1 or a[0]['form']!='13F-HR' or not d['rows']:return
 r={}
 for cu,n,t,v,h in d['rows']:
    z=r.setdefault(cu,[cu,n,t,0,0]);z[3]+=v;z[4]+=h
 return dict(source='financeapis.dev',filing=a[0],top=sorted(r.values(),key=lambda z:(-z[3],z[0]))[:10])
def generate():
 panel={};skips=[];checks=[];seen={}
 for y in range(2014,2025):
    tally={};providers=collections.Counter()
    for c in load('managers'):
        n=f'{y}-{c}'
        a=load('form/'+n) if Path('form/'+n+'.json').exists() else None
        b=fromapi(load('filings/'+n)) if Path('filings/'+n+'.json').exists() else None
        if a and b:checks.append([n,a['filing']['accession']==b['filing']['accession'],[(k[0],k[3]) for k in a['top']]==[(k[0],k[3]) for k in b['top']]])
        extra=Path('original/'+n+'.json')
        z=load('original/'+n) if extra.exists() else a or b
        if not z or not z['top'] or not f'{y}-10-01'<=z['filing']['filedDate']<=f'{y}-12-20':
            skips.append(n);continue
        providers['SEC original' if extra.exists() else 'FormThirteen' if a else 'financeapis.dev']+=1
        for i,(cu,issuer,kind,value,shares) in enumerate(z['top']):
            row=tally.setdefault(cu,dict(cusip=cu,name=issuer,kind=kind,votes=0,points=0,managers=[]))
            row['votes']+=1;row['points']+=10-i;row['managers'].append(c)
    arr=sorted(tally.values(),key=lambda r:(-r['votes'],-r['points'],r['cusip']))
    taken=set();out=[]
    for r in arr:
        code=r['cusip'][:6]
        if code in taken:continue
        taken.add(code);out.append(r)
        if len(out)==20:break
    panel[str(y)]=out
    seen[y]=dict(providers)
 save('pool',panel);save('coverage',dict(counts=seen,unavailable=skips,overlaps=checks))
 print(seen)
if __name__=='__main__':generate()
