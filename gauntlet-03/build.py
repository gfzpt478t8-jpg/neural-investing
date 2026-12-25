from gather import *
data={k:load(k)for k in ['primary','dow','audit','managers','coverage','index/sources']}
data['links']={}
for year,positions in load('pool').items():
    for m in sorted(set(t for r in positions for t in r['managers'])):
        n=year+'-'+m
        for prefix in ['original','form','filings']:
            if Path(prefix+'/'+n+'.json').exists():
                z=load(prefix+'/'+n)
                fi=z['filing'] if prefix!='filings'else z['filings'][0]
                data['links'][n]=[fi['filedDate'],fi['primaryDocUrl']]
                break
raw=json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).replace('</','<\\/')
Path('Neural-Investing-03.html').write_text(Path('view.html').read_text().replace('$$DATA$$',raw))
