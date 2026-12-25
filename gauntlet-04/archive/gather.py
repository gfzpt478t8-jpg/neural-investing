from pathlib import Path
import json,subprocess,time,concurrent.futures,collections
cache=Path('/tmp/manager03');cache.mkdir(exist_ok=True)
def load(p):return json.loads(Path(str(p)+'.json').read_text())
def save(p,obj):Path(str(p)+'.json').write_text(json.dumps(obj,indent=1,allow_nan=False))
def top(rows):
 d={}
 for r in rows:
    if r['putCall'] or r['sshPrnamtType']!='SH' or r['sshPrnamt']<=0 or r['value']<=0:continue
    cu=r['cusip']
    z=d.setdefault(cu,[cu,r['nameOfIssuer'],r['titleOfClass'],0,0]);z[3]+=r['value'];z[4]+=r['sshPrnamt']
 return sorted(d.values(),key=lambda z:(-z[3],z[0]))
def get(pair):
 y,c=pair
 name=f'{y}-{c}'
 p=cache/name
 url=f'https://formthirteen.com/api/v1/edgar/forms/13f/holdings/{c}/{y}-Q2/{y}-Q3'
 if not p.exists():
    time.sleep(.65)
    a=subprocess.run(['curl','-sSL','--max-time','24',url,'-o',str(p),'-w','%{http_code}'],capture_output=True)
    if a.stdout!=b'200':
        print(name,a.stdout,flush=True)
        if a.stdout==b'429': raise RuntimeError('quota')
        return
 try:
    a=json.load(p.open());fs=a['provenance']['q2Filings'];rows=top(a['holdings'])
    if len(fs)!=1 or fs[0]['form']!='13F-HR' or not f'{y}-10-01'<=fs[0]['filedDate']<=f'{y}-12-20' or not rows: print(name,'check',len(rows),[(x['form'],x['filedDate']) for x in fs],flush=True);return
    assert a['provenance']['q2']==str(y)+'-Q3' and fs[0]['cik']==c
    save('form/'+name,dict(source=url,filing=fs[0],n=len(rows),top=rows[:10]))
 except Exception as e:print(name,str(e)[:90],flush=True)
if __name__=='__main__':
 with concurrent.futures.ThreadPoolExecutor(3) as pool:list(pool.map(get,[(y,c)for y in range(2014,2025) for c in load('managers')]))
