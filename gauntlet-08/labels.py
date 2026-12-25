import json,duckdb,re
from collections import defaultdict
from pathlib import Path
mem=json.load(open('universe/members.json'))
d=duckdb.connect(config={'threads':3,'memory_limit':'480MB'})
d.execute("""create view iv as select * from read_parquet('/tmp/membership_intervals.pq');
create view p as select * from read_parquet('/tmp/prices.pq')""")
def days(y):
 return d.execute(f"""select ticker,cast("end" as date) from iv where start<='{y}-12-20' and ("end" is null or "end">'{y}-12-20')""").fetchall()
def base(t):return re.sub(r'-[0-9]{6}$','',t).replace('.','-')
if __name__=='__main__':
 a=set();b=set()
 for y,ls in mem.items():
  u={base(t) for t,e in days(y)};v={base(x['ticker']) for x in ls}
  a|=u-v;b|=v-u
  print(y,len(u),len(v),len(u-v))
 print('archive',*sorted(a));print('raw',*sorted(b))
