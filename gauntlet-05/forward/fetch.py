import concurrent.futures, json, os, re, subprocess, time
from pathlib import Path
from xml.etree import ElementTree as ET
os.chdir(Path(__file__).parent)
def get(url,key):
    p=Path('tmp')/key
    if not p.exists():
        time.sleep(.65)
        result=subprocess.run(['curl','-fsSL','--max-time','35',url],capture_output=True)
        if result.returncode:raise RuntimeError(result.stderr[:120])
        p.write_bytes(result.stdout)
    return p.read_text(errors='replace')
def rows(items):
    d={}
    for r in items:
        if r['putCall'] or r['sshPrnamtType']!='SH': continue
        v,h=int(r['value']),int(r['sshPrnamt'])
        if min(v,h)<=0:continue
        cu=r['cusip'].strip()
        z=d.setdefault(cu,[cu,r['nameOfIssuer'],r['titleOfClass'],0,0]);z[3]+=v;z[4]+=h
    return sorted(d.values(),key=lambda z:(-z[3],z[0]))
def fetch(cik):
    url='https://formthirteen.com/api/v1/edgar/forms/13f/holdings/'+cik+'/2026-Q2/2026-Q3'
    info=dict(cik=cik,form_url=url)
    try:
        x=json.loads(get(url,cik+'.form'))
        a=x['provenance']
        assert a['q2']=='2026-Q3' and a['cik']==cik
        fs=a['q2Filings']
        info['form_filings']=fs
        data=rows(x['holdings'])
        if len(fs)==1 and fs[0]['form']=='13F-HR' and data and '2026-10-01'<=fs[0]['filedDate']<='2026-12-20':
            return dict(info,source=url,filing=fs[0],n=len(data),top=data[:10])
    except Exception as e:
        info['form_note']=str(e)
    src=info['sec_url']='https://data.sec.gov/submissions/CIK'+cik+'.json'
    try:
        files=json.loads(get(src,cik+'.sec'))['filings']['recent']
        info['latest_record']=files['filingDate'][0]
        info['latest_13f']=[dict(form=fo,date=da,accession=ac,reportDate=dt)for fo,da,ac,dt in zip(files['form'],files['filingDate'],files['accessionNumber'],files['reportDate']) if '13F'in fo][:1]
        ids=[i for i,f in enumerate(files['form']) if f=='13F-HR' and files['reportDate'][i]=='2026-09-30' and '2026-10-01'<=files['filingDate'][i]<='2026-12-20']
        if not ids:return dict(info,reason='No original Q3 filing in SEC submissions snapshot')
        assert len(ids)==1
        i=ids[0]; acc=files['accessionNumber'][i]
        base=f'https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace("-","")}/'
        filing=dict(cik=cik,form='13F-HR',accession=acc,filedDate=files['filingDate'][i],primaryDocUrl=base+files['primaryDocument'][i])
        info['filing']=filing
        index=get(base+acc+'-index.htm',cik+'.htm')
        tables=[p for p in re.findall(r'href="([^"]+\.xml)"',index,re.I) if 'primary_doc' not in p.lower() and '/xsl' not in p.lower()]
        assert len(tables)==1,tables
        source='https://www.sec.gov'+tables[0]
        xm=ET.fromstring(get(source,cik+'.xml'))
        data=rows([{s:(r.findtext('.//{*}'+s)or'').strip()for s in ('putCall','sshPrnamtType','sshPrnamt','value','nameOfIssuer','cusip','titleOfClass')}for r in xm])
        return dict(info,source=source,n=len(data),top=data[:10])
    except Exception as e:
        return dict(info,reason='SEC fetch failed: '+str(e))
def one(c):
    obj=fetch(c)
    print(c,obj.get('n'),obj.get('reason'),flush=True)
    Path('tmp/'+c+'.json').write_text(json.dumps(obj,indent=1))
if __name__=='__main__':
    Path('tmp').mkdir(exist_ok=True)
    managers=json.load(open('managers.json'))
    with concurrent.futures.ThreadPoolExecutor(3) as e:list(e.map(one,managers))
    Path('snapshots.json').write_text(json.dumps({c:json.load(open('tmp/'+c+'.json'))for c in managers},indent=1))
