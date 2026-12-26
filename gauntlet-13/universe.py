"""Rebuild lagged issuer data from a restored Gauntlet 08 and 12 checkout."""
import os,sys
from inputs import get,save,Path
root=Path(sys.argv[1]).resolve()
prior={r['cik']for r in get(root/'gauntlet-12/universe.json.gz')}
cwd=Path.cwd()
sys.path.insert(0,str(root/'gauntlet-08'))
os.chdir(root/'gauntlet-08')
from samples import panels
_,data,_=panels()
os.chdir(cwd)
keys='y label ticker cik cap industry value low m g date id'.split()
rows=[dict({k:x[k]for k in keys},training=x['cik'] in prior) for x in data]
save('universe.json.gz',rows)
