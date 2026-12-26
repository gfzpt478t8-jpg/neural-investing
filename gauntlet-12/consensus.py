"""Rebuild historical estimate sensitivity using only EPS fields, tickers and dates."""
from inputs import get,save,sys,Path
import csv,hashlib,math
path=Path(sys.argv[1])
a=get('universe.json.gz')
companies={(x['label'],x['y']+1) for x in a if x['label']==x['ticker']}
rows=[]
for r in csv.DictReader(path.open()):
 t,d=r['ticker'],r['earnings_date']
 if (t,int(d[:4])) not in companies:continue
 try: e,v=map(float,(r['eps_estimate'],r['eps_actual']))
 except ValueError:continue
 if math.isfinite(e+v):rows.append([t,d,e,v])
assert len(rows)==len({(t,d)for t,d,*_ in rows})
save('consensus.json.gz',dict(source='https://raw.githubusercontent.com/dylan-jeon/earnings-surprise-analysis/main/output/pead_full_results.csv',sha256=hashlib.sha256(path.read_bytes()).hexdigest(),data=rows))
print(len(rows),len(set(r[0]for r in rows)))
