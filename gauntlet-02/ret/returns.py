"""Recompute USD gross terminal wealth for USD 1 invested at the 2021-12-31 close."""
from pathlib import Path
import math, json, os

os.chdir(Path(__file__).parent)
def compute(rows):
    for ticker, row in rows.items():
        p=row['adjusted_usd']
        first=p['2021-12-31']
        row['factor2022']=p['2022-12-30']/first
        row['factor']=p['2025-12-31']/first
        if ticker=='OPEN':
            w=row['warrants']
            # No dividend/split event in adjusted series. Match actual price before adding units.
            assert abs(first-14.61)<1e-5 and abs(p['2025-12-31']-5.83)<1e-5
            row['factor']=(5.83+sum(w['closing_usd'].values())/w['shares_required'])/14.61
        if 'annual_pct' in row:
            alt=math.prod(1+x/100 for x in row['annual_pct'].values())
            row['relative_price_difference']=alt/(p['2025-12-31']/first)-1
            row['relative_price_difference_2022']=(1+row['annual_pct']['2022']/100)/row['factor2022']-1
        else:
            assert not row['dividends']
            checks=row['price_check']['provider_series_usd']
            row['relative_price_difference']=checks['2025-12-31']/checks['2021-12-31']/row['factor']-1
            row['relative_price_difference_2022']=checks['2022-12-30']/checks['2021-12-31']/row['factor2022']-1
        assert row['factor2022']>0 and row['factor']>0
    return rows
if __name__=='__main__':
    rows=compute(json.loads(Path('observations.json').read_text()))
    assert set(rows)==(set(Path('../names.txt').read_text().split())-set('ML ME CZOO FTCH XM CFLT'.split()))|{'SPY'}
    Path('returns.json').write_text(json.dumps(rows,indent=2))
    print(max(abs(v[k]) for k in ('relative_price_difference','relative_price_difference_2022') for v in rows.values()))
