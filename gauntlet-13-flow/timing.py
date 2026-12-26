"""Diagnostic only. Condition on December universe and filing screen, omit December factors."""
from market import inputs
from match import read,cache
from collections import defaultdict
from bisect import bisect_right
from datetime import date
import calendar,json
from pathlib import Path

def build():
    db,_=inputs(cache)
    panel=read('panel.json.gz')
    prices=defaultdict(dict)
    q=db.execute("""select ticker,cast(date as date),adj_close from prices
                    where date>='2014-11-01' and adj_close>0""")
    while batch:=q.fetchmany(25000):
        for ticker,d,x in batch:prices[ticker][d]=x
    days=sorted(prices['SPY'])
    out={}
    for m in read('market.json'):
        y=m['y']
        latest=max(max(v[2],v[4])for v in panel[str(y)]['managers'].values())
        start=days[bisect_right(days,date.fromisoformat(latest))]
        book=prices[m['label']]
        if start not in book:continue
        row=dict(latest=latest,entry=start.isoformat())
        for h in (1,3,6,12,24):
            if h==24 and not m['stop24']:continue
            mo=start.month-1+h
            year,month=start.year+mo//12,1+mo%12
            end=date(year,month,min(start.day,calendar.monthrange(year,month)[1]))
            mark=min(days[bisect_right(days,end)-1],date.fromisoformat(m['stop24'] if h==24 else m['stop']))
            if mark in book and mark>=start:row[str(h)]=book[mark]/book[start]
        out[f"{y}/{m['cik']}"]=row
    Path('timing.json').write_text(json.dumps(out,sort_keys=True,separators=(',',':')))
if __name__=='__main__':build()
