"""Rebuild with Python and a cache directory, optional financeapis.dev Viking snapshots."""
import json,re,sys,hashlib,subprocess
from pathlib import Path
from collections import defaultdict, Counter
from zipfile import ZipFile
from datetime import datetime
root=Path(__file__).resolve().parent
cache=Path(sys.argv[1]) if __name__=='__main__' and len(sys.argv)>1 else root/'cache'
managers='0000102909 0000093751 0000354204 0001214717 0000902219 0000019617 0001364742 0001103804 0001350694 0001167483 0001061165'.split()
recent=__name__=='__main__' and '--recent' in sys.argv
if recent:
    managers.remove('0000019617') # amended
    managers[managers.index('0001364742')]='0002012383'
periods=('30-SEP-2025','31-DEC-2025') if recent else ('30-JUN-2013','30-SEP-2013')
cut='2026-03-25' if recent else '2013-12-20'
suffix='25' if recent else ''
sec='https://www.sec.gov/files/structureddata/data/form-13f-data-sets/2013q{}_form13f.zip'
form='https://formthirteen.com/api/v1/edgar/forms/13f/holdings/{}/2013-Q2/2013-Q3'

def fetch(file,url):
    cache.mkdir(exist_ok=True)
    p=cache/file
    if not p.exists():subprocess.run(['curl','-fsSL',url,'-o',str(p)],check=True)
    return p

def extract():
    prices=defaultdict(list)
    filings={}
    names=defaultdict(set)
    shares=defaultdict(Counter)
    sources={}
    for q in (3,4):
        url=sec.format(q)
        if recent:
            stub='01sep2025-30nov2025' if q==3 else '01dec2025-28feb2026'
            url=url.replace('2013q'+str(q),stub)
        path=fetch((('20254' if q==3 else '20261') if recent else f'2013{q}')+'.zip',url)
        sources[url]=hashlib.sha256(path.read_bytes()).hexdigest()
        with ZipFile(path) as z:
            for row in z.read('SUBMISSION.tsv').decode('latin1').splitlines()[1:]:
                acc,date,typ,cik,period=row.split('\t')[:5]
                if cik not in managers or period not in periods or not typ.startswith('13F-HR'):continue
                when=datetime.strptime(date,'%d-%b-%Y').date().isoformat()
                if when>cut:continue
                assert typ=='13F-HR' and not any(r[:2]==[cik,period] for r in filings.values())
                filings[acc]=[cik,period,when]
            for row in z.read('COVERPAGE.tsv').decode('latin1').splitlines()[1:]:
                cols=row.split('\t')
                if cols[0] in filings:filings[cols[0]].append(cols[9])
            for row in z.open('INFOTABLE.tsv'):
                if row[:20].decode('latin1') not in filings:continue
                acc,_,name,kind,cusip,_,val,n,u,opt=row.decode('latin1').split('\t')[:10]
                cusip=cusip.strip()
                if opt or u!='SH': continue
                names[cusip].add(name)
                if filings[acc][1]==periods[1] and int(n)>0 and int(val)>0:
                    prices[cusip].append((1 if recent else 1000)*int(val)/int(n))
                shares[acc][cusip]+=int(n)
    assert len(shares)==len(managers)*2
    return filings,names,shares,sources,prices

def norm(s):
    s=re.sub(r'/[A-Z]{2,3}/?|\([A-Z]{2,3}\)','',s.upper())
    terms={'INTERNATIONAL':'INTL','TECHNOLOGIES':'TECH','TECHNOLOGY':'TECH','INDUSTRIES':'INDS','GROUP':'GRP','SERVICES':'SVCS','RESOURCES':'RES','SYSTEMS':'SYS','HOLDINGS':'HLDGS','ENERGY':'ENER','COMMUNICATIONS':'COMMUNICATIONS'}
    return ''.join(terms.get(x,x) for x in re.findall('[A-Z0-9]+',s) if x not in 'THE AND INC NEW CO COMPANY CORP CORPORATION INCORPORATED LIMITED LTD DEL'.split())

def build():
    filings,names,shares,sources,prices=extract()
    targets=json.loads((root/('new.json' if recent else 'targets.json')).read_text())
    if recent:targets={x["ticker"]:x["name"] for x in targets}
    idx=defaultdict(set)
    for k,variants in names.items():
        for name in variants:idx[norm(name)].add(k)
    links={}
    for t,s in targets.items():
        if len(norm(s))<4 or len(idx[norm(s)])!=1:continue
        k=next(iter(idx[norm(s)]))
        links[t]=[s,k,sorted(names[k])]
    dupe=Counter(r[1] for r in links.values())
    links={t:r for t,r in links.items() if dupe[r[1]]==1}
    from statistics import median
    (root/f'prices{suffix}.json').write_text(json.dumps({t:median(prices[k]) for t,(_,k,_) in links.items() if prices[k]},sort_keys=True))
    print(len(links))
    scores=defaultdict(list)
    evidence={}
    checks={}
    for c in managers:
        a,b=sorted((acc for acc in filings if filings[acc][0]==c),key=lambda acc:filings[acc][1])
        x,y=shares[a],shares[b]
        if not recent and c in managers[-4:]:
            doc=json.loads(fetch(c+'.2013',form.format(c)).read_text())
            assert [doc['provenance'][k][0]['accession'] for k in ['q1Filings','q2Filings']]==[a,b]
            delta=Counter()
            for h in doc['holdings']:
                if not h.get('putCall') and h['sshPrnamtType']=='SH':delta[h['cusip'].strip()]+=h['deltaShares']
            diff=[k for k in set(x)|set(y)|set(delta) if y[k]-x[k]!=delta[k]]
            assert not diff
            checks[form.format(c)]=len(set(x)|set(y))
        if not recent and c=='0001103804':
            for q,key in enumerate([a,b],2):
                counts={k:v for k,v in shares[key].items() if v}
                p=cache/f'v{q}.json'
                if p.exists():assert json.loads(p.read_text())==[key,counts]
                checks['financeapis.dev get_13f_holdings '+c+f' 2013-Q{q} raw topN=500']=hashlib.sha256(json.dumps([key,counts],sort_keys=True).encode()).hexdigest()
        for t,(_,k,_) in links.items():
            l,r=x[k],y[k]
            evidence.setdefault(t,[]).append([l,r])
            scores[t].append((r>l)-(r<l) if l+r else None)
    data=dict(managers=managers,scores={('2025' if recent else '2013'):scores},shares=evidence,links=links,filings=filings,sources=sources,checks=checks)
    (root/f'flows{suffix}.json').write_text(json.dumps(data,sort_keys=True,separators=(',',':')))
    print(len(links),[sum(v[i]!=None for v in scores.values()) for i in range(len(managers))])

if __name__=='__main__':build()
