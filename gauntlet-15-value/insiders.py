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

def quarter(z, issuers, year, stats):
    start, stop = f'{year}-09-21', f'{year}-12-20'
    docs = {}
    for r in records(z,'SUBMISSION'):
        c = r['ISSUERCIK'].lstrip('0')
        if c not in issuers or not start<=iso(r['FILING_DATE'])<=stop: continue
        if r['DOCUMENT_TYPE'] not in ('4','5'):
            stats['otherForms']+=1
            continue
        docs[r['ACCESSION_NUMBER']] = c,iso(r['FILING_DATE'])
    owners = defaultdict(set)
    for r in records(z,'REPORTINGOWNER',docs):
        if r['RPTOWNERCIK'].isdigit():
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
        yield c,a,tuple(sorted(owners[a])),filed,date,code,n*price

def aggregate(trades, stats):
    # Connected co-filers count as one reporting group even across accessions.
    groups = {}
    totals = Counter()
    bydoc = {}
    for a,owners,filed,date,code,amount in trades:
        group = set(owners).union(*(groups.get(o,set()) for o in owners))
        for o in group: groups[o]=group
        totals[code]+=amount
        d=bydoc.setdefault(a,dict(owners=owners,filed=filed,first=date,last=date,P=0,S=0))
        d['first']=min(date,d['first'])
        d['last']=max(date,d['last'])
        d[code]+=amount
    def count(k):
        return len({min(groups[d['owners'][0]]) for d in bydoc.values() if d[k]})
    buyers,sellers=count('P'),count('S')
    stats['jointDocuments']+=sum(len(d['owners'])>1 for d in bydoc.values())
    stats['documents']+=len(bydoc)
    dollars=lambda value:float(round(value,2))
    evidence=[]
    for a,d in sorted(bydoc.items()):
        evidence.append(dict(accession=a,owners=d['owners'],filed=d['filed'],first=d['first'],last=d['last'],
                             purchases=dollars(d['P']),sales=dollars(d['S'])))
    return dict(buyers=buyers,sellers=sellers,purchases=dollars(totals['P']),sales=dollars(totals['S']),
                cluster=buyers>=2 and totals['P']>totals['S'],accessions=sorted(bydoc),evidence=evidence)

def main(cache):
    cache.mkdir(parents=True,exist_ok=True)
    with gzip.open(ROOT.parent/'gauntlet-09/universe.json.gz') as f:
        universe=json.load(f)
    rows,sources,diagnostics={},{},{}
    for year in range(2014,2025):
        issuers={r['cik'] for r in universe if r['y']==year}
        ledger=defaultdict(list)
        stats=Counter()
        for q in (3,4):
            path=cache/f'{year}q{q}_form345.zip'
            url=BASE+path.name
            if not path.exists():
                subprocess.run(['curl','-fsSL','--retry','2',url,'-o',str(path)],check=True)
            sources[url]=hashlib.sha256(path.read_bytes()).hexdigest()
            with ZipFile(path) as z:
                for c,*trade in quarter(z,issuers,year,stats): ledger[c].append(trade)
        table={c:aggregate(ledger[c],stats) for c in sorted(issuers)}
        stats.update(issuers=len(table),withTrade=len([r for r in table.values() if r['accessions']]),
                     clusters=sum(r['cluster'] for r in table.values()))
        print(year,stats,flush=True)
        rows[str(year)]=table
        diagnostics[str(year)]=stats
    assert sum(map(len,rows.values()))==len(universe)==3203
    caveats=[
        'Use original Forms 4 and 5 only. Both SEC filing and transaction dates must fall from September 21 through December 20 inclusive. Ignore amendments and late reports.',
        'Non-derivative P acquisitions and S dispositions include private transactions and planned trades. Exclude swaps and require positive price and shares. USD amounts use reported prices times shares before rounding.',
        'Common, ordinary share and capital stock titles are text matches across issuer classes. Derivatives, units, preferred and restricted securities are excluded.',
        'Each connected group of joint reporting owners counts once per side. Related owners filing separately can still overlap. A zero indicates no qualifying disclosure in this extract.',
        'A cluster requires two or more buying groups and total purchases strictly exceeding sales. SEC quarterly archives may reflect later data corrections.'
    ]
    (ROOT/'insiders.json.gz').write_bytes(gzip.compress(json.dumps(dict(rows=rows,sources=sources,diagnostics=diagnostics,
        caveats=caveats),sort_keys=True,separators=(',',':'),allow_nan=False).encode(),mtime=0))

if __name__=='__main__':
    main(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT.parent/'cache15')
