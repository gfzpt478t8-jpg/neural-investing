from pathlib import Path
import gzip,json
P=Path(__file__).resolve().parent
cache=P.parent/'cache17'
def read(n):
    return json.load((gzip.open if str(n).endswith('.gz') else open)(P/n))
def save(n,x):
    data=json.dumps(x,allow_nan=False,separators=(',',':'),sort_keys=True).encode()
    (P/n).write_bytes(gzip.compress(data,mtime=0) if n.endswith('.gz') else data+b'\n')
cfg=read('protocol.json')
