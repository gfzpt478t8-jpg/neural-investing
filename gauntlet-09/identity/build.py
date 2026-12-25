"""Generate conservative issuer exclusion sets using only identifiers and names."""
from pathlib import Path
from collections import defaultdict
import gzip,json,re
P=Path(__file__).resolve().parent
def read(n):
    k,tail=n.split('/',1)
    for folder in (k,'gauntlet-'+k[1:]):
        p=P.parent.parent/folder/tail
        if p.exists():return json.load(gzip.open(p) if p.suffix=='.gz' else p.open())
    raise FileNotFoundError(n)
def ids(rows):return {r['cik'] for r in rows if r['cik']}
def norm(s):
    s=re.sub(r'\b(INC|INCORPORATED|CORP|CORPORATION|PLC|THE|CO|COMPANY|LLC|LTD|GROUP|HOLDING|HOLDINGS|NEW|DE|DEL|NV|MD|PA|VA|OR|TX|NY|CA|OH|NJ|GA|MA|USA|LIMITED|PARENT|I|II|III|LP|OF|AND|NEW|COM|SA|LP|IN)\b','',s.upper())
    return re.sub('[^A-Z0-9]','',s)
# Exclusion groups only. Never splice prices or accounts across CIKs.
# Manual review of multiple CIKs per ticker and normalized SEC name collisions.
near = {
'Broadcom':'1054374 1730168',
'Allergan':'850693 1578845 884629',
'Chubb':'20171 896159',
'DuPont and Dow':'30554 1666700 1751788 29915 1755672',
'Fox':'1308161 1754301',
'TechnipFMC':'1135152 1681459',
'Ingersoll Rand':'1466258 1699150',
'Johnson Controls':'833444 53669',
'Arconic':'4281 1790982',
'ADT':'1546640 1703056',
'Coca Cola Enterprises':'1491675 804055',
'Dun Bradstreet':'1115222 1799208',
'DirecTV':'1465112 1234308',
'Express Scripts':'1532063 885721',
'Gannett':'39899 1635718',
'Kraft':'1103982 1545158 1637459',
'Perrigo':'1585364 820096',
'SanDisk':'1000180 2023554',
'Steris':'1757898 815065',
'Caesars':'858339 1590895 1610979 1635863',
'Match and IAC':'891103 1575189 1800227',
'Constellation Energy':'1868275 1004440',
'Liberty Global':'1570585 1316631',
'Raytheon':'101829 1047122',
'L3 Harris':'202058 1039101',
'Viacom':'813828 1339947',
'Warner':'1437107 1105705',
'Charter and Time Warner Cable':'1091667 1377013',
'Ameren':'1002910 1135361',
'Berkshire':'1067983 1081316',
'CenterPoint':'1130310 48732 1042773',
'FedEx':'1048911 230211 2082247',
'FirstEnergy':'1031296 2038118',
'Kinder Morgan':'1506307 888228',
'Noble Energy':'72207 1647513',
'NextEra':'753308 1603145',
'Oneok':'1039684 909281',
'Spectra':'1373835 1394074',
'Andeavor':'50104 1507615',
'Fortune Brands':'1519751 789073',
'Catalent':'1596783 1416083',
'Targa':'1389170 1379661',
'NRG':'1013871 1567683 1637757',
'Chesapeake':'895126 1483096 1532930'
}
def main():
    m=read('g08/prices/marks.json.gz')
    o=read('g08/prior.json.gz')
    b=[r for r in read('g08/weights.json.gz') if r['sample']=='broad']
    p=read('g07/sec/panel.json.gz')
    u=read('g08/universe/members.json')
    assert {(x['y'],x['ticker'],x['cik'])for x in m}=={(int(y),x['ticker'],x['cik'])for y,rows in u.items() for x in rows}
    M,O,B=map(ids,[m,o,b])
    assert (len(M),len(O),len(B))==(715,116,382)
    groups=defaultdict(set)
    for x in m:
        if x['cik']:groups[x['label']].add(x['cik'])
    labels={k:sorted(v)for k,v in groups.items()if len(v)>1}
    edges=[set(v) for v in labels.values()]+[set(v.split())for v in near.values()]
    def close(seed):
        old=set()
        while old!=seed:
            old=seed
            seed=seed.union(*(s for s in edges if seed&s))
        return sorted(seed,key=int)
    block=dict(prior=close(O),scored=close(O|B),all=close(M|O))
    idx=defaultdict(set)
    for x in p+m:
        if x['cik']:idx[norm(x['name'])].add(x['cik'])
    rejects={'AMERICANINTERNATIONAL','BEDBATHBEYOND','TECHNOLOGIES',''}
    remaining={n:sorted(v)for n,v in idx.items()if v&(M|O) and v-set(block['all'])}
    assert set(remaining)<=rejects,remaining
    assert {'1054374','1441634','1649338','1730168','104207','1618921'}<=set(block['prior'])
    assert set(block['prior'])<=set(block['scored'])<=set(block['all'])
    audit=dict(raw={'prior':len(O),'scored':len(B|O),'all':len(M|O)},expanded={k:len(v)for k,v in block.items()},labels=labels,remaining=remaining,
       addedInAnnualPanel=sorted(ids(p)&(set(block['all'])-(M|O))),unmapped=sorted({x['ticker']for x in m if not x['cik']}))
    for k,data in [('audit',audit),('blocked',block)]:
        (P/(k+'.json')).write_text(json.dumps(data,sort_keys=True,indent=1)+'\n')
    print(audit['raw'],audit['expanded'],len(audit['addedInAnnualPanel']),remaining)
if __name__=='__main__':main()
