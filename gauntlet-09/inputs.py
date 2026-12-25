from pathlib import Path
import json,gzip,sys
def get(path):
 return json.load(gzip.open(path) if str(path).endswith('.gz')else open(path))
def save(path,data):
 s=json.dumps(data,allow_nan=False,default=lambda v:v.item(),separators=(',',':'),sort_keys=True)
 Path(path).write_bytes(gzip.compress(s.encode(),mtime=0) if path.endswith('.gz')else s.encode())
def import08():
 import os
 wd=Path.cwd()
 src=next(p.resolve() for p in (Path('../gauntlet-08'),Path('../g08')) if p.exists())
 sys.path.insert(0,str(src))
 from samples import panels
 os.chdir(src);_,b,l=panels();os.chdir(wd)
 keep='ticker cik y label industry cap net cash debt id date mom scope strict entry stop exit factor monthly'.split()
 save('universe.json.gz',[{k:r[k]for k in keep}for r in b])
 save('coverage.json',dict(total=len(l),eligible=len(b)))
if __name__=='__main__':import08()
