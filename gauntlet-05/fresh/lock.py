from pathlib import Path
import json
root = Path(__file__).resolve().parent
def read(n):return json.loads((root/n).read_text())
def save(n,x):(root/n).write_text(json.dumps(x,indent=2))
def lock():
    src=read('2024-0001067983.json')
    assert len(src['filings'])==1 and src['filings'][0]['form']=='13F-HR' and src['filings'][0]['filedDate']<'2024-12-20'
    holdings=sorted(src['rows'],key=lambda x:(-x[3],x[0]))[:30]
    ticks="AAPL AXP BAC KO CVX OXY MCO KHC CB DVA C KR SIRI VRSN V MA AMZN AON COF NU ALLY TMUS CHTR LPX FWONK LLYVK DPZ LLYVA HEI-A POOL".split()
    ids="320193 4962 70858 21344 93410 797468 1059556 1637459 896159 927066 831001 56873 908937 1014473 1403161 1141391 1018724 315293 927628 1691493 40729 1283699 1091667 60519 1560385 1560385 1286681 1560385 46619 945841".split()
    assert len(ticks)==len(ids)==len(holdings)==30
    return [dict(ticker=t,name=a[1],cik=c,cusip=a[0],title=a[2],position=a[3],shares=a[4])for a,t,c in zip(holdings,ticks,ids)]
if __name__=='__main__':save('pool.json',lock())
