from collections import defaultdict, Counter
from datetime import date
from inputs import read,key

cfg=read('protocol.json')
identity=read('identity.json.gz')
names={(y,c):(cap,industry,cusip)for y,c,cap,industry,cusip in identity['rows']}
insiders=read('insiders.json.gz')['rows']
docs=defaultdict(list)
filings={a:r for q in read('additional.json.gz').values() for a,r in q['rows'].items()}
for q in read('annual.json.gz').values():
    for a,facts in q['facts'].items():
        c,filed,end=identity['meta'][a]
        item=dict(cik=c,filed=filed,end=end,facts=facts)
        assert filings.setdefault(a,item)==item
for a,r in filings.items():
    docs[r['cik']].append((r['end'],r['filed'],a))

def yields(r):
    cutoff=r['entry']
    end,filed,a=max((v for v in docs[r['cik']] if v[1]<cutoff),default=(None,None,None))
    if not a or (date.fromisoformat(cutoff)-date.fromisoformat(end)).days>cfg['maxAge']:return {}
    assert end<=filed<cutoff
    f=filings[a]['facts']
    def first(tags):
        return next((f[t] for t in tags.split() if t in f),None)
    pref=f.get('PreferredStockValue',0)
    b=first('StockholdersEquity StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest')
    e=first('NetIncomeLossAvailableToCommonStockholdersBasic NetIncomeLoss ProfitLoss')
    d=first('DepreciationDepletionAndAmortization DepreciationAndAmortization Depreciation DepreciationDepletionAndAmortizationPropertyPlantAndEquipment')
    o=first('NetCashProvidedByUsedInOperatingActivities NetCashProvidedByUsedInOperatingActivitiesContinuingOperations')
    z=dict(book=b-pref if b is not None else None,earnings=e,cash=e+d if None not in (e,d) else None,cfo=o,
           buyback=f.get('PaymentsForRepurchaseOfCommonStock'))
    if 'AssetsCurrent' in f and 'Liabilities' in f:z['ncav']=f['AssetsCurrent']-f['Liabilities']-pref
    return dict(accession=a,**{k:v/r['cap'] for k,v in z.items() if v is not None})

def providers():
    positions={}
    for y,f in read('form13.json.gz').items():
        api=read('finance13.json')[y]
        assert f['provenance']['q2Filings']==api['filings']
        assert all(t['filedDate']<y+'-12-20' for t in api['filings'])
        sh={r['cusip']:r['sshPrnamt'] for r in f['holdings'] if not r['putCall'] and r['sshPrnamtType']=='SH' and r['sshPrnamt']>0}
        assert sh==dict(api['shares']) and len(sh)==len(api['shares'])
        positions[y]=sh
    return positions

def build(april):
    held=providers()
    rev={key(r):r for r in read('reversal.json.gz')}
    groups=defaultdict(list)
    for r in read('april.json.gz' if april else 'market.json.gz'):
        y,c=key(r)
        cap,industry,u=names[y,c]
        if not april:
            r.update(rev[y,c],cap=cap,cluster=insiders[str(y)][c]['cluster'],held=u in held[str(y)] if u else None)
        r.update(yields(r),size=1/r['cap'],industry=industry)
        groups[y+int(april)].append(r)
    for rows in groups.values():
        for k in cfg['primary']:
            eligible=sorted([r for r in rows if r.get(k,0)>0],key=lambda r:(-r[k],r['cik']))
            for i,r in enumerate(eligible):r[k+'Rank']=1-i/len(eligible)
        for r in rows:
            ranks=[r.get(k+'Rank',0) for k in cfg['primary']]
            if min(ranks)>0:r['composite']=sum(ranks)/3
            r['value']=max(ranks)>.80
    return groups
