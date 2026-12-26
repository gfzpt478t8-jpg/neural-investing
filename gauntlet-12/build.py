from inputs import get,json,Path
d=get('results.json')
c=get('checks.json')
h=get('guidance/pairs.json')
for x in h:
 for k in ('accession','forecast_accession','mid','cik','earlier_disclosures'):x.pop(k,None)
s=Path('view.html').read_text().replace('DATA_JSON',json.dumps([d,c,h],separators=(',',':'),allow_nan=False).replace('<',r'\u003c'))
Path('Neural-Investing-12.html').write_text(s)
