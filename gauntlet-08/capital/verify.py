"""Cross-check archived panel entries with SEC Companyfacts by accession."""
from collections import Counter
import gzip,json
from pathlib import Path
from datetime import date
import sys
import urllib.request
from tempfile import TemporaryDirectory
import time

P=Path(__file__).parent
sample=['320193','789019','1018724','1000697','80424','1045810','34088','2488','200406','21344','773840','101829','93410','796343','78003','63908','909832','104169','1014473','1001250','1011006']
def run(cache):
    records={cik:[]for cik in sample}
    for r in json.load(gzip.open(P/'panel.json.gz')):
        if r['cik']in records:records[r['cik']].append(r)
    results=[]
    for cik,rows in records.items():
        path=cache/cik
        url=f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json'
        if not path.exists():
            if len(sys.argv)>1:continue
            time.sleep(.5)
            path.write_bytes(urllib.request.urlopen(url).read())
        facts=json.load(path.open())['facts']
        for r in rows:
            observed=set()
            def check(key,tags,unit='USD'):
                if r[key]==None:return None
                values=[]
                for t in tags:
                    raw=facts['dei' if t.startswith('Entity')else 'us-gaap'].get(t,{}).get('units',{}).get(unit,[])
                    def bydate(a):
                        if a['accn']!=r['id'] or a['filed']>str(r['y'])+'-12-20':return False
                        observed.add(a['filed'])
                        if t.startswith('Entity'):return True
                        d=date.fromisoformat(a['end'])
                        days=(date.fromisoformat(r['end'])-d).days
                        if abs(days-(365 if key=='prior_sales'else 0))>18:return False
                        return 'start'not in a or abs((d-date.fromisoformat(a['start'])).days-91*r['quarters'])<18
                    vals={a['val']/1e6 for a in raw if bydate(a)}
                    if len(vals)!=1:return 'unavailable'
                    values.append(vals.pop())
                return 'match' if abs(sum(values)-r[key])<.00001 else 'different'
            shareTag=r['sharesBasis']
            if shareTag=='weightedBasic':shareTag='WeightedAverageNumberOfSharesOutstandingBasic'
            results.append(dict(cik=cik,url=url,id=r['id'],assets=check('assets',['Assets']),cash=check('cash',r['cashBasis']),debt=check('debt',r['debtBasis']),shares=check('shares',[shareTag],'shares'),sales=check('sales',[r['salesBasis']]),prior_sales=check('prior_sales',[r['salesBasis']]),ebit=check('ebit',['OperatingIncomeLoss'])))
            if observed and observed!={r['filed']}:results[-1].update(datasetFiled=r['filed'],companyFactsFiled=sorted(observed))
    print(len(results),len(set(r['cik']for r in results)))
    for k in ('assets','debt','cash','shares','sales','prior_sales','ebit'):print(k,Counter(r[k]for r in results))
    (P/'verification.json').write_text(json.dumps(results,separators=(',',':')))
if __name__=='__main__':
    with TemporaryDirectory()as d:run(Path(sys.argv[1]if len(sys.argv)>1 else d))
