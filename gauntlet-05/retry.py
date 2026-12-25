from pathlib import Path
import subprocess,json,time,concurrent.futures,datetime
def job(r):
 t=r['ticker'];c=str(int(r['cik']))
 f=Path('/tmp/gauntlet03-sec/'+c)
 if not f.exists():
    time.sleep(.5)
    subprocess.run(['curl','-fsSL','--max-time','35','--retry','1','https://data.sec.gov/api/xbrl/companyfacts/CIK'+c.zfill(10)+'.json','-o',str(f)])
 if not r.get('live') or Path("live/"+t+".json").exists():return
 url='https://query1.finance.yahoo.com/v8/finance/chart/'+t+'?period1=1417392000&period2=1798156800&interval=1d&events=div%2Csplits'
 p=Path('/tmp/g03-ret/'+t+'.q1')
 if not p.exists():
    subprocess.run(['curl','-fsSL','--max-time','25',url,'-o',str(p)])
 try:
    x=json.load(p.open())['chart']['result'][0];a={datetime.datetime.fromtimestamp(d,datetime.timezone.utc).date().isoformat():v for d,v in zip(x['timestamp'],x['indicators']['quote'][0]['close']) if v}
    w={k:v for k,v in a.items()if '2026-12-10'<=k<='2026-12-18'};day=max(w)
    assert x['meta']['symbol']==t and x['meta']['currency']=='USD'
    data=dict(ticker=t,source=url,date=day,spot=round(w[day],2),splits=[s for s in x.get('events',{}).get('splits',{}).values()if s['date']>1797638400])
    Path('live/'+t+'.json').write_text(json.dumps(data));print(t,day,data['spot'])
 except Exception as e:print(t,'quote missing',e)
if __name__=='__main__':
 pool=json.load(open('fresh/pool.json'))
 if Path('forward/pool.json').exists():pool.extend(r|{'live':True}for r in json.load(open('forward/pool.json'))if r.get('cik'))
 with concurrent.futures.ThreadPoolExecutor(3) as e:list(e.map(job,pool))
