from inputs import get,Path,json
def concise(x):
 return [x['ticker'],x['entry'],x['filed'],x['annual'],x['cik'],x['m'],x['change'],x['imp'],x['fcf'],x['cfo'],x['delta1'],x['factor']-1,x['exit'],x['sale']and x['sale']['shares']]
pairs={k:[[concise(r['case'])]+list(map(concise,r['peers']))for r in p]for k,p in get('pairs.json.gz').items()}
d=dict(rows=get('annual.json'),cases=pairs,diag=get('diagnostics.json'),deletions=get('deletions/results.json'),audit=get('audit.json'))
s=Path('view.html').read_text().replace('DATA_JSON',json.dumps(d,allow_nan=False,separators=(',',':')).replace('<',r'\u003c'))
Path('Neural-Investing-11.html').write_text(s)
