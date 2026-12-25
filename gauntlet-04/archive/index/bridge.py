"""Consolidate Caterpillar segment borrowings from the Q3 balance sheets."""
import json
from pathlib import Path
here=Path(__file__).parent
p=here/'fund/panel.json'
rows=json.loads(p.read_text())
for y,(url,entries)in json.loads((here/'cat.json').read_text()).items():
    r=rows[y+'-CAT']
    assert len(entries)==(5 if y=='2024'else 6)
    labels=['Short-term borrowings']*(len(entries)-4)+['Current portion']*2+['Noncurrent debt']*2
    amounts=[]
    for label,entry in zip(labels,entries):
        num=entry[2]if entry[1]=='$'else entry[1]
        q=r['provenance']['sales'][1]
        amounts.append(dict(tag=label+' / '+entry[0],value=float(num.replace('—','0').replace(',','')),filed=q['filed'],end=q['end'],accn=q['accn'],form='10-Q'))
    r['provenance'].update(debt=amounts,balance_sheet_url=url)
    r['debt']=sum(v['value'] for v in amounts)
    r['notes']=sorted(set(r['notes']+['Debt includes captive finance borrowings'])-{'No mapped debt figure','Consolidated financial debt unavailable. Captive finance operations have separate borrowings.'})
p.write_text(json.dumps(rows,indent=1,allow_nan=False))
