from peers import *
d={k:read(k)for k in ['market','calibration','repair','capital']}
d['securities']=[{k:v for k,v in x.items()if k in ('ticker','year','bucket','group','M','need','m','key','factor','score','pool','macro','flat','lower','higher','value','adjust','quality')or k.endswith('Tie')}for x in read('securities')]
payload=json.dumps(d,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
Path('Neural-Investing-06.html').write_text(Path('view.html').read_text().replace('/*DATA*/',payload))
