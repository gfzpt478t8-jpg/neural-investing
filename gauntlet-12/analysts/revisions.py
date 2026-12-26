"""Exploratory manual labels from the same news archive. No returns used for labels.
Scan EPS estimate or forecast headlines for direction, retain named broker, single subject,
one direction. Omit management, industry commentary, mixed, rumored and trading-response stories.
"""
from pathlib import Path
import csv,io,json,sys,hashlib
from zipfile import ZipFile
from datetime import datetime
import duckdb
ROOT=Path(__file__).parent
UP={129380,129613,222955,264918,265824,343988,380897,638151,688667,768547,898511,925145,1098597,1158778,1233837}
DOWN={39957,44010,61064,105362,203820,214046,223440,251250,263211,264269,264381,264438,344030,357756,400651,485183,488481,523422,623238,687187,710597,792865,1044599,1179759,1186298,1284726,1299252,1299342,1351870,1372823}
data=Path(sys.argv[1])
m=duckdb.read_parquet(str(data/'membership_intervals.parquet')).fetchall()
out=[]
with ZipFile(data/'k.zip')as z,z.open('analyst_ratings_processed.csv')as f:
 for row in csv.reader(io.TextIOWrapper(f,encoding='utf8')):
  if len(row)!=4 or not row[0].isdigit():continue
  i=int(row[0])
  if i not in UP|DOWN:continue
  d=row[2][:10]
  t,=[t for t,a,b in m if t.split('-')[0]==row[3]and str(a.date())<=d and (not b or str(b.date())>d)]
  assert datetime.fromisoformat(row[2]).tzinfo
  out.append(dict(ticker=t,source=i,date=d,published=row[2],direction=1 if i in UP else -1,headline_sha256=hashlib.sha256(row[1].encode()).hexdigest()))
assert len(out)==len(UP|DOWN)
(ROOT/'revisions.json').write_text(json.dumps(out,separators=(',',':')))
