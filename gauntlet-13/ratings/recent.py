"""Optional TickerTick rebuild. Read titles only from the public reverse chronological feed."""
import bz2,html,json,re,sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from collections import Counter
import duckdb
ROOT=Path(__file__).parent
NY=ZoneInfo('America/New_York')
URL='https://tickertick.com/datasets/TickerTick-stock-news-dataset.2025-05-26.json.bz2'
YEAR='2024-11-01'
END='2025-05-26'
GRADE=re.compile(r'\b(upgrade[ds]|downgrade[ds])\b',re.I)
TARGET=re.compile(r'\b(raises?|raised|lifts?|lifted|boosts?|boosted|increases?|increased|cuts?|lowered|lowers?|trims?|trimmed|reduced|reduces?|slashes|slashed)\b.{0,65}\bprice target\b|\bprice target (raised|lifted|boosted|increased|cut|lowered|trimmed|reduced|slashed)\b',re.I)
OMIT=re.compile('Wall Street Zen|StockNews.com|Zacks|Average Price Target|Consensus Price Target|Shares (Rise|Fall|Jump|Drop|Gain|Slide|Surge|Soar)|Price Targets|Earnings Calendar|Following|Why |Rating Changes|After |Upcoming|Stocks to',re.I)
FILTER=re.compile(b' (upgrades |downgrades |upgraded |downgraded |price target |PT (to|from) )',re.I)
def read(path,members):
    index=duckdb.read_parquet(str(members)).fetchall()
    pairs={(t,str(a.date()),str(b.date())if b else '9999')for t,a,b in index}
    symbols={t for t,a,b in pairs}
    with (bz2.open(path,'rb') if str(path).endswith('.bz2') else open(path,'rb'))as f:
        for i,b in enumerate(f):
            if not FILTER.search(b):continue
            try:x=json.loads(b)
            except ValueError:continue
            stamp=datetime.fromtimestamp(x['unix_timestamp'],NY)
            day=str(stamp.date())
            if day<'2024-10-25':return
            if not YEAR<=day<END or len(x.get('tickers_direct',[]))!=1:continue
            symbol=x['tickers_direct'][0].upper()
            if symbol not in symbols:continue
            title=html.unescape(x['title'])
            if OMIT.search(title)or not re.search(r'\((?:(?:NYSE|NASDAQ):\s*)?'+re.escape(symbol)+r'\)',title,re.I):continue
            if not any(t==symbol and a<=day<b for t,a,b in pairs):continue
            grade=GRADE.search(title);tar=TARGET.search(title)
            if not (grade or tar):continue
            votes=[]
            if grade:votes.append(1 if grade[0].lower().startswith('up')else -1)
            if tar:votes.append(1 if (tar[1]or tar[2]).lower().startswith(('rais','lift','boost','increas'))else -1)
            if len(set(votes))!=1:continue
            yield [symbol,day,votes[0],x['id'],x['unix_timestamp']]
if __name__=='__main__':
    rows=list(read(*sys.argv[1:]))
    print(len(rows),len(set(x[0]for x in rows)),Counter(x[1][:7]for x in rows))
    (ROOT/'recent.json').write_text(json.dumps(rows,separators=(',',':')))
