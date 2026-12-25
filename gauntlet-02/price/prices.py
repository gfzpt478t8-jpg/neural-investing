"""Recompute the as-traded close using the embedded source extracts."""
import json
from pathlib import Path
from datetime import datetime,timezone
here=Path(__file__).parent
def reconstruct(raw):
    out={}
    for symbol,r in raw.items():
        urls=[]
        notes=[]
        if 'yahoo' in r:
            y=r['yahoo']
            assert datetime.fromtimestamp(y['utc'],timezone.utc).date().isoformat()=='2021-12-30'
            assert y['currency']=='USD'
            day='2021-12-30'
            price=round(y['quote_close']*y['split_multiple'],2)
            urls.append(y['source'])
            if 'split_proof' in y:urls.append(y['split_proof'])
            notes.append(f"{y['issuer']} · {y['ticker']} Yahoo quote.close {y['quote_close']} × {y['split_multiple']} for subsequent splits. No dividend adjustment.")
        if 'sec' in r:
            s=r['sec']
            st,cu,t,n,desc,p=s['row'].split('|')
            secday={'20211231':'2021-12-30','20211230':'2021-12-29'}[st]
            if 'yahoo' in r:assert (day,price)==(secday,float(p))
            else: day,price=secday,float(p)
            urls+=[s['source'],'https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data']
            notes.append(f"SEC NSCC {st}, {cu} {t}, prior-day close {p}. The archive was published later and retrospectively records the close.")
        if symbol=='MNDY':
            urls.append('https://www.sec.gov/Archives/edgar/data/1845338/000008025522001842/mndy13gdec21.htm')
            notes.append('Altimeter 13F lists MONDAY COM LTD as 001176213. Issuer name matched to MNDY, listed CUSIP M7S64H106, independently verified against Schedule 13G.')
        assert price>0
        out[symbol]=dict(price=price,date=day,sources=urls,notes=' '.join(notes))
    return out
if __name__=='__main__':
    raw=json.loads((here/'raw_prices.json').read_text())
    out=reconstruct(raw)
    assert len(out)==31
    (here/'prices.json').write_text(json.dumps(out,indent=2))
