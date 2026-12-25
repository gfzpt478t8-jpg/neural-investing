from fetch import read,cached
from statements import extract,SALES
from pathlib import Path
import json
out={};cache={}
for fn in ['panel','../index/fund/panel']:
    p=read(fn+'.json')
    for k,z in p.items():
        a=z['provenance'].get('sales',[])
        if len(a)!=3 or z['ebit'] is None:continue
        prev=a[2]
        if z['cik'] not in cache:cache[z['cik']]=extract(read(cached(z['cik'])))
        raw=cache[z['cik']]
        choices=[v for v in raw if v['tag']in SALES and v.get('start')==prev['start'] and v['end']==prev['end'] and v['filed']<=a[0]['filed'] and v['form']=='10-Q']
        if not choices:continue
        old=max(choices,key=lambda v:(v['filed'],v['tag']==prev['tag']))
        if abs(old['value']-prev['value'])>.05*abs(old['value']):
            print(k,z['ticker'],round(old['value']),round(prev['value']))
            out[k]=dict(original=old,recast=prev)
Path('mixed.json').write_text(json.dumps(out,indent=1))
