"""Cross-check a fixed set of issuer-years against SEC Companyfacts by accession."""
from fetch import load,save,P,tmp,selection,stock,group
from replay import derive
from datetime import date
import sys,time,subprocess
issuers='88205 97216 3453 30697 38725 42888 45876 48287 61986 74303'.split()
def collect(rows,selected):
    result={};tmp.mkdir(exist_ok=True)
    for c in issuers:
        p=tmp/(c+'.cf')
        url=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(c):010d}.json'
        if not p.exists():
            time.sleep(.5)
            subprocess.run(['curl','-fsSL','--max-time','60',url,'-o',str(p)],check=True)
        facts=load(p)['facts']['us-gaap']
        for k,r in rows.items():
            ref=selected[k]
            if ref['cik']!=c or r['ic']is None:continue
            f={}
            for tag in stock:
                obs=facts.get(tag,{}).get('units',{}).get('USD',[])
                values={x['val']/1e6 for x in obs if x['accn']==k and abs((date.fromisoformat(x['end'])-date.fromisoformat(ref['end'])).days)<18}
                if len(values)==1:f[tag]=next(iter(values))
            q=group(ref)
            meta=load(tmp/(q+'.json.gz'))['facts'][k]
            result[k]=dict(url=url,facts=f,statement={t:v for t,v in meta.items()if t in stock})
    save(P/'sample.json.gz',result)

if __name__=='__main__':
    rows=load(P/'data.json.gz')
    selected,_=selection()
    if '--download' in sys.argv:collect(rows,selected)
    sample=load(P/'sample.json.gz')
    assert set(sample)=={a for a,r in rows.items()if selected[a]['cik']in issuers and r['ic']is not None}
    direct=0;deltas=[]
    for k,item in sample.items():
        f=item['facts'];g=item['statement']
        for field,v in g.items():
            assert abs(f[field]-v)<1e-5,(k,field)
            direct+=1
        alternate,_=derive({t:f[t]for t in g})
        full,_=derive(f)
        if abs(full['ic']-rows[k]['ic'])>1e-5:deltas.append(abs(full['ic']/rows[k]['ic']-1))
        assert all(alternate[t]is not None and abs(v-alternate[t])<1e-5 for t,v in rows[k].items()),(k,alternate,rows[k])
    print(len(sample),'Companyfacts capital checks for',len(issuers),'issuers passed',direct,'matched reported fields')
    print(len(deltas),'different totals when adding alternative tags, max relative change',max(deltas,default=0))
