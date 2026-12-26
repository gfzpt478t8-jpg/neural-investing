from inputs import get,json,Path
q=get('predictions.json.gz')
data=dict(results=get('results.json'),sensitivity=get('sensitivity.json'),reaction=get('reaction.json')['average'],
 holdings={k:[[r['t'],round(r['engine'],5),r['hit'],round(r['ret'],6),r['ann']]for r in sorted(rows,key=lambda a:-a['engine']) if r['engineLeg']==1]for k,rows in q.items()})
s=Path('view.html').read_text().replace('DATA_JSON',json.dumps(data,allow_nan=False,separators=(',',':')).replace('<',r'\u003c'))
Path('Neural-Investing-13.html').write_text(s)
