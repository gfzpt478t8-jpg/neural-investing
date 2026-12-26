"""Rebuild insider aggregates with python3 insiders.py [cache]."""
import gzip, hashlib, json, re, subprocess, sys
from collections import Counter, defaultdict
from datetime import datetime
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
BASE = 'https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/'
EXCLUDE = re.compile(r'\b(unit[s]?|warrant[s]?|preferred|option[s]?|restricted|rights?|debenture[s]?|note[s]?|convertible)\b',re.I)
COMMON = re.compile(r'\bcommon\b|\bordinary shares?\b|\bcapital stock\b',re.I)

@lru_cache(None)
def iso(d):
    return datetime.strptime(d,'%d-%b-%Y').date().isoformat() if d else ''

def records(z, name, wanted=None):
    with z.open(name+'.tsv') as f:
        keys = next(f).decode('utf-8-sig').strip().split('\t')
        assert keys[0]=='ACCESSION_NUMBER'
        for line in f:
            if wanted is not None and line[:20].decode('latin1') not in wanted:
                continue
            yield dict(zip(keys,line.decode('latin1').rstrip('\r\n').split('\t')))

def quarter(z, year, stats):
    start, stop = f'{year}-01-01', f'{year}-03-25'
    docs = {}
    for r in records(z,'SUBMISSION'):
        c = r['ISSUERCIK'].lstrip('0')
        if not c.isdigit() or not start<=iso(r['FILING_DATE'])<=stop: continue
        if r['DOCUMENT_TYPE'] not in ('4','5'):
            stats['otherForms']+=1
            continue
        docs[r['ACCESSION_NUMBER']] = c,iso(r['FILING_DATE'])
    owners = defaultdict(set)
    actors=set()
    for r in records(z,'REPORTINGOWNER',docs):
        if r['RPTOWNERCIK'].isdigit():
            if re.search(r'director|officer',r['RPTOWNER_RELATIONSHIP'],re.I):
                actors.add(r['ACCESSION_NUMBER'])
            owners[r['ACCESSION_NUMBER']].add(str(int(r['RPTOWNERCIK'])))
    for r in records(z,'NONDERIV_TRANS',docs):
        code = r['TRANS_CODE']
        if code not in ('P','S'): continue
        a = r['ACCESSION_NUMBER']
        c,filed = docs[a]
        date = iso(r['TRANS_DATE'])
        if not start<=date<=filed:
            stats['outsideTradeWindow']+=1
            continue
        title = r['SECURITY_TITLE']
        if not COMMON.search(title) or EXCLUDE.search(title):
            stats['otherSecurity']+=1
            continue
        if r['TRANS_ACQUIRED_DISP_CD']!=dict(P='A',S='D')[code] or r['EQUITY_SWAP_INVOLVED'].lower() in ('true','1'):
            stats['directionOrSwap']+=1
            continue
        n = Decimal(r['TRANS_SHARES'] or 0)
        price = Decimal(r['TRANS_PRICEPERSHARE'] or 0)
        if not owners[a] or n<=0 or price<=0:
            stats['missingOwnerOrAmount']+=1
            continue
        stats[code]+=1
        after = Decimal(r['SHRS_OWND_FOLWNG_TRANS']) if r['SHRS_OWND_FOLWNG_TRANS'] else None
        direct = r['DIRECT_INDIRECT_OWNERSHIP']=='D'
        yield c,a,tuple(sorted(owners[a])),filed,date,code,n,n*price,after,direct,a in actors,title.strip().lower()

def usd(x):
    return float(round(x,2))

def aggregate(trades):
    groups,totals,sides,documents={},Counter(),defaultdict(set),set()
    by_person=defaultdict(list)
    for a,owners,filed,date,code,n,amount,after,direct,actor,title in trades:
        group=set(owners).union(*(groups.get(o,set()) for o in owners))
        for o in group:groups[o]=group
        documents.add(a)
        totals[code]+=amount
        sides[code].add(owners[0])
        if len(owners)==1:
            sign=1 if code=='P' else -1
            by_person[owners[0]].append((a,date,sign*n,sign*amount,after,direct,actor,title))
    actors=0
    proof=[]
    for person,history in sorted(by_person.items()):
        direct=[r for r in history if r[5]]
        if not any(r[6] and r[2]>0 for r in direct):continue
        actors+=1
        if sum(r[3] for r in history)<100000 or len({r[7] for r in direct})!=1:continue
        dollars=sum(r[3] for r in direct)
        added=sum(r[2] for r in direct)
        last=max(r[1] for r in direct)
        balances=[r[4] for r in direct if r[1]==last]
        if None in balances or dollars<100000 or added<=0:continue
        before=max(balances)-added
        if before<0 or added*10<before:continue
        proof.append(dict(actor=person,before=float(before),added=float(added),net=usd(dollars),
                          last=last,accessions=sorted({r[0] for r in history})))
    def count(k):return len({min(groups[o]) for o in sides[k]})
    return dict(buyers=count('P'),sellers=count('S'),purchases=usd(totals['P']),sales=usd(totals['S']),
                conviction=bool(proof),actors=actors,proof=proof),sorted(documents)

def save(name,v):
    data=json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    (ROOT/name).write_bytes(gzip.compress(data,mtime=0))

def main(cache):
    cache.mkdir(parents=True,exist_ok=True)
    rows,sources,diagnostics,documents={},{},{},{}
    for year in range(2014,2020):
        ledger=defaultdict(list)
        stats=Counter()
        path=cache/f'{year}q1_form345.zip'
        url=BASE+path.name
        if not path.exists():
            subprocess.run(['curl','-fsSL','--retry','2',url,'-o',str(path)],check=True)
        sources[url]=hashlib.sha256(path.read_bytes()).hexdigest()
        with ZipFile(path) as z:
            for c,*trade in quarter(z,year,stats):ledger[c].append(trade)
        table,docs={},{}
        for c,h in ledger.items():table[c],docs[c]=aggregate(h)
        stats.update(issuers=len(table),convictions=sum(r['conviction'] for r in table.values()),
                     filings=sum(map(len,docs.values())))
        print(year,stats,flush=True)
        rows[str(year)]=table
        documents[str(year)]=docs
        diagnostics[str(year)]=stats
    caveats=[
        'SEC original Forms 4/5 only. Transaction and filing dates Jan 1 through Mar 25 inclusive. Non-derivative common or ordinary shares P acquisitions and S dispositions. Positive prices and shares, no swaps. Missing CIK means no qualifying trade in this archive.',
        'Connected joint filers count once per side. Totals include direct and indirect investments. Conviction uses only single-owner filings with a direct purchase by an officer or director, one direct security title, and at least $100,000 net purchases both directly and across that person’s sole filings.',
        'Net direct shares acquired must be positive and >=10% of estimated opening balance, including new positions. Approximate opening shares as largest reported direct balance on final trade day less net P/S shares. Exclude missing balances and negative estimates. Grants, corporate actions and other transactions may distort this proxy.',
        'P/S includes private and potentially scheduled trades. Dollar totals use reported prices. Ignore later amendments. SEC archives may include corrections.'
    ]
    save('insiders.json.gz',dict(rows=rows,sources=sources,diagnostics=diagnostics,caveats=caveats))
    save('accessions.json.gz',documents)

if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'cache18')
