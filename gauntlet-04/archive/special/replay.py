from pathlib import Path
import json
root=Path(__file__).parent
marks=json.loads((root/'marks.json').read_text())
ret=json.loads((root.parent/'ret'/'panel.json').read_text())
out={}
def mark(k):
 v,shares,url=marks[k]
 return round(v*1000/shares,2)
for k,q in ret.items():
 if q['ticker'] not in ('AABA','LBRDK','CZR-old','ATVI'):continue
 y=int(k[:4]);nextkey=str(y+1)+k[4:]
 src=[marks[k][2]]
 if q['provenance']:src.append(q['provenance'])
 entry=mark(k)
 if nextkey in marks:
    exit_price=mark(nextkey);src.append(marks[nextkey][2])
 note='State Street 13F implied year-end prices rounded to cents. '
 if q['ticker']=='AABA':
    src.append('https://www.sec.gov/Archives/edgar/data/1011006/000119312521025849/d109455dncsr.htm')
    if y==2018:
        exit_price=51.50
        note+='Cash floor only. No market price for liquidation claim. Year-end NAV was $23.21 per share. '
 if q['ticker']=='CZR-old':
    src.append('https://www.sec.gov/Archives/edgar/data/1590895/000119312520196232/d940333d8k.htm')
    exit_price=12.41
    note+='Cash for non-electing shareholder held at zero interest. '
 if q['ticker']=='ATVI':
    div=.34 if y==2017 else .37
    src.append('https://www.sec.gov/Archives/edgar/data/718877/000071887720000003/atvi-12312019x10xk.htm')
    exit_price+=div
    note+=f'Annual dividend of USD {div} held in cash. '
 out[k]=dict(price=q['price'],date=q['date'],factor=exit_price/entry,notes=note+f'USD {entry} to {exit_price:.2f} including cash.',sources=src)
assert len(out)==9
(root/'panel.json').write_text(json.dumps(out,indent=1))
