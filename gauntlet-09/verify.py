from inputs import get
from model import dcf
import numpy as np
from scipy.stats import rankdata
import math
D=get('results.json');Z=get('audit.json.gz');F=get('fits.json');Q=get('checks.json')
sec={x['id']:x for x in get('sec/panel.json.gz')}
ids=get('identity/blocked.json')
a=[r for r in Z if not r['virgin']];x=[r for r in Z if r['virgin']]
assert len(a)==1485 and len(x)==179 and len({(r['y'],r['cik'])for r in Z})==1664
assert not {r['cik']for r in a}&set(ids['prior'])
assert not {r['cik']for r in x}&set(ids['scored'])
assert all(r['cik']in ids['all'] for r in Z)
assert sum(r['local']>0 for r in a)==1390
assert all(t['last']<=k+'-09-30'for k,t in get('selection.json')['training'].items())
for r in Z:
 y=r['y'];cut=str(y)+'-12-20'
 assert max(r['filed'],r['date'],sec[r['lag']]['filed'])<=cut<r['entry']
 assert abs(math.prod(r['monthly'])-r['factor'])<1e-8
 assert abs(dcf(r['m'],r['G'],r['need'],r['w'])-r['ev']/r['s'])<1e-7
 if r['needG']!=None:assert abs(dcf(r['m'],r['needG'],r['M'],r['w'])-r['ev']/r['s'])<1e-7
 if r['realM']!=None:
  b=sec[r['outcome']]
  assert b['cik']==r['cik'] and b['filed']<=str(y+3)+'-09-30' and b['filed']>cut and b['m']==r['realM']
for mode in ('main','combined','style','strict','later','first','avoid'):
 assert D[mode]['exposure']<1e-8
for o in ('primary','growth','hedge'):assert Q[o]['exposure']<1e-8
for r in D['main']['annual']:
 b=[v for v in a if v['y']==r['year']-1];w=np.array([v['weight']for v in b])
 assert abs(abs(w).sum()-2)<1e-9 and abs(sum(w))<1e-9
 for k in ('m','g','mom','low','value','cap'):assert abs(w@rankdata([v[k]for v in b]))<1e-8
 for industry in {v['industry']for v in b}:assert abs(sum(v['weight'] for v in b if v['industry']==industry))<1e-8
 assert abs(sum(v['contribution'] for v in b)-r['gap'])<1e-9
assert D['fresh']['n']==0 and D['style']['n']==168
assert abs(F['main']['gap']['alpha']-Q['primary']['fit']['alpha'])<1e-8
assert D['main']['stats']['gap']['lo']<0 and D['main']['stats']['delta']['avg']<0
assert abs(D['main']['stats']['gap']['avg']-.00613238844348)<1e-8
print('PASS for 1664 distinct issuer-years, DCF inversions, year labels, exposures, archive totals and rejection gate')
