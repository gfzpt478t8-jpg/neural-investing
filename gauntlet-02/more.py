from reports import *
def sub(pair):
 s,c=pair
 if (dest/s).exists() or not (dest/(s+'.json')).exists():return
 accn=max((r for t,r in tags(s)),key=lambda r:r['filed'])['accn']
 base=f"https://www.sec.gov/Archives/edgar/data/{int(c)}/{accn.replace('-','')}/"
 for v in json.load(open(dest/(s+'.json')))['filings']['files']:
    if v['filingFrom']>'2021-12-30' or v['filingTo']<'2021-10-01':continue
    p=dest/v['name']
    if not get('https://data.sec.gov/submissions/'+v['name'],p):continue
    j=json.load(open(p))
    if accn in j['accessionNumber']:
        url=base+j['primaryDocument'][j['accessionNumber'].index(accn)]
        (dest/(s+'.url')).write_text(url)
        print(s,url,get(url,dest/s),flush=True);return
with concurrent.futures.ThreadPoolExecutor(3) as ex:list(ex.map(sub,json.load(open('ids.json')).items()))
