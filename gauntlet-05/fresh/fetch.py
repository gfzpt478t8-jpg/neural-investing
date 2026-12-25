from datetime import datetime, timezone
from lock import *
import subprocess,concurrent.futures,zipfile,math,time
def day(t):return datetime.fromtimestamp(t,timezone.utc).date().isoformat()
def download(row):
    t=row['ticker']
    for n in ('2','1'):
        u=f'https://query{n}.finance.yahoo.com/v8/finance/chart/{t}?period1=1417392000&period2=1798156800&interval=1d&events=div%2Csplits'
        p=Path('/tmp/g03-ret')/(t+'.q'+n)
        try:
            if p.exists():b=p.read_bytes()
            else:
                time.sleep(.2)
                b=subprocess.run(['curl','-fsSL','--max-time','25','-A','Mozilla/5.0',u],capture_output=True,check=True).stdout
            a=json.loads(b)['chart']['result'][0]
            m=a['meta']
            assert m['currency']=='USD' and m['symbol']==t
            dates=[day(d) for d in a['timestamp']]
            closes=dict(zip(dates,a['indicators']['quote'][0]['close']))
            adj=dict(zip(dates,a['indicators']['adjclose'][0]['adjclose']))
            signal='2024-12-20';start='2024-12-31';end='2025-12-31'
            y={'source':u,'name':m.get('longName'),'close':{d:closes.get(d)for d in [signal,start,end]},'adjusted':{d:adj.get(d)for d in [start,end]},'splits':{day(s['date']):[s['numerator'],s['denominator']]for s in a.get('events',{}).get('splits',{}).values() if day(s['date'])>signal},'dividends':{day(x['date']):x['amount']for x in a.get('events',{}).get('dividends',{}).values() if start<day(x['date'])<=end}}
            y['prev']={d:closes[max(k for k in dates if k<d and closes[k]is not None)]for d in set(y['dividends']) | {'CB':{'2025-09-12','2025-12-12'},'AON':{'2025-11-03'}}.get(t,set())}
            y['momentum']={d:adj.get(d)for d in ['2023-12-29','2024-11-29']}
            print(t,y['close'],y['splits'],flush=True)
            return t,y
        except Exception as e:print(t,str(e),flush=True)
    return t,{}
def main():
    with concurrent.futures.ThreadPoolExecutor(4)as e: data=dict(e.map(download,lock()))
    save('quotes.json',data)
if __name__=='__main__':main()
