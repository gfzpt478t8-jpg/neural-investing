from pathlib import Path
import csv,json
ROOT=Path(__file__).parent
def read(n):return json.loads((ROOT/n).read_text())
def save(n,d):(ROOT/n).write_text(json.dumps(d,ensure_ascii=True))
def run(write=True):
  history=list(csv.DictReader((ROOT/'history').open()))
  intervals=list(csv.DictReader((ROOT/'intervals').open()))
  matching=read('map.json')if (ROOT/'map.json').exists()else {}
  sets={}
  for y in range(2014,2025):
    when=f'{y}-12-20'
    names={x['ticker']:x['company']for x in intervals if x['start_date']<=when<(x['end_date']or '9999')}
    tickers=next(r['tickers'].split(',')for r in reversed(history)if r['date']<=when)
    assert sorted(tickers)==sorted(names) and len(tickers)>=498
    sets[str(y)]=[dict(ticker=t,name=names[t],cik=matching.get(str(y),{}).get(t))for t in tickers]
    if write:print(y,len(tickers),sum(bool(r['cik'])for r in sets[str(y)]))
  if write:save('members.json',sets)
  return sets
if __name__=='__main__':run()
