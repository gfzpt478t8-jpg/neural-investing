"""Cross-check financeapis.dev observations and derive CFO less capex where available."""
from pathlib import Path
import json,subprocess,concurrent.futures,datetime,time
cache=Path('/tmp/ed');cache.mkdir(exist_ok=True)
def fetch(p):
 s=p.name.split('-')[0];m=json.loads(p.read_text());f=cache/s
 url='https://data.sec.gov/api/xbrl/companyfacts/CIK'+m['cik']+'.json'
 if not f.exists():
  time.sleep(.45)
  if subprocess.run(['curl','-fLsS','--max-time','35','-A','NeuralInvestingResearch/1.0',url,'-o',str(f)]).returncode: return
 try:a=json.loads(f.read_text())['facts']['us-gaap']
 except Exception:return
 def lookup(c,d):
  return [x['val'] for x in a.get(c,{}).get('units',{}).get('USD',[]) if x.get('start')==d[0] and x.get('end')==d[1] and x.get('accn')==d[5] and x.get('filed')==d[2]]
 out=[]
 for d in m['rows']:
  if d[2]>'2025-06-30':continue
  out.append([d[1],d[5],all(v in lookup(c.split(':')[-1],d) for c,v,w in d[6]),lookup('NetCashProvidedByUsedInOperatingActivities',d),lookup('PaymentsToAcquirePropertyPlantAndEquipment',d)])
 Path('check',s+'.json').write_text(json.dumps(dict(url=url,rows=out)))
if __name__=='__main__':
 Path('check').mkdir(exist_ok=True)
 with concurrent.futures.ThreadPoolExecutor(3) as ex:
  list(ex.map(fetch,[p for p in Path('data').glob('*-revenue.json') if not Path('check',p.name.split('-')[0]+'.json').exists()]))
