"""Cross-check against parsed providers. Original SEC pairs control eligibility."""
from match import read,cache
from collections import Counter
import json
from pathlib import Path

def audit():
    d=read(cache/'2014.json.gz')
    finance=read('finance.json')
    raw=read('raw.json')
    verified={}
    out={}
    for c in read('extra.json')+read('supplement.json'):
        info=d['managers'].get(c)
        if not info:continue
        one={k:v[3][c] for k,v in d['securities'].items() if c in v[3]}
        check={}
        if c in raw:
            assert raw[c][0]==info[3]
            assert raw[c][1]=={k:v[1] for k,v in one.items() if v[1]}
            check['rawMatched']=len(raw[c][1])
        doc=cache/(c+'.form')
        if not doc.exists():doc=cache/(c.lstrip('0')+'.form')
        if doc.exists() and 'holdings' in (f:=json.loads(doc.read_bytes())):
            prov=f['provenance']
            if [[x['accession'] for x in prov[k]] for k in ('q1Filings','q2Filings')]==[[info[1]],[info[3]]]:
                delta=Counter()
                for r in f['holdings']:
                    if not r.get('putCall') and r['sshPrnamtType']=='SH':
                        delta[r['cusip'].strip().upper()]+=r['deltaShares']
                err=[k for k in set(one)|set(delta) if delta[k]!=one.get(k,[0,0])[1]-one.get(k,[0,0])[0]]
                check['deltaErrors']=len(err)
                if not err:
                    verified[c]=dict(delta=dict(delta),accessions=[info[1],info[3]])
        if finance.get(c) and finance[c][0]==info[3]:
            vals=finance[c][1]
            check['topChecked']=len(vals)
            check['topMatched']=sum(one.get(k.upper().strip(),[0,0])[1]==v for k,v in vals)
        out[c]=check
    Path('form.json').write_text(json.dumps(verified,sort_keys=True,separators=(',',':')))
    Path('providers.json').write_text(json.dumps(out,sort_keys=True))
    print(len(out),len(verified),sum(x.get('topChecked',0)>0 for x in out.values()),sum(x.get('topMatched',0)>0 and c in verified for c,x in out.items()))
if __name__=='__main__':audit()
