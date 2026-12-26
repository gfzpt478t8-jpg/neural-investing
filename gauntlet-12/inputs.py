from pathlib import Path
import json,gzip,sys
def get(path):
 return json.load(gzip.open(path) if str(path).endswith('.gz')else open(path))
def save(path,data):
 s=json.dumps(data,allow_nan=False,default=lambda v:v.item(),separators=(',',':'),sort_keys=True)
 Path(path).write_bytes(gzip.compress(s.encode(),mtime=0) if path.endswith('.gz')else s.encode())
