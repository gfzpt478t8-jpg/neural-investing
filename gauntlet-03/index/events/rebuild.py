"""Rebuild old DuPont shareholder outcomes with distributions held in cash."""
import json
from pathlib import Path

base = Path(__file__).parent
records = json.loads((base/'observations.json').read_text())
marks = records['state_street_usd_thousands_shares']
sec = 'https://www.sec.gov/Archives/edgar/data/'
annual = sec+'30554/000003055418000002/dd-12x31x201710xk.htm'
panel = {}

def price(mark):
    thousands, shares, _ = marks[mark]
    return round(1000*thousands/shares,2)

def add(start, end, quote, date, settlement, terminal, notes, urls):
    year = start[:4]
    panel[year+'-DD-old'] = dict(
        factor=terminal/price(start), price=quote, date=date,
        notes=f'Old DuPont. SEC FTD {settlement} prior close. Year-end State Street 13F implied prices rounded to cents. Entry USD {price(start):.2f}. All dividends held in cash. '+notes,
        sources=[records['ftd_source_december'][year],marks[start][2],marks[end][2],*urls])

d14, d15, d16, d17, cc = '2014263534109','2015263534109','2016263534109','201726078J100','2015163851108'
add(d14,d15,73.29,'2014-12-19','2014-12-22',
    price(d15)+.47+.49+.38+.38+(price(cc)+.55+.03)/5,
    'End USD 66.60 plus 1.72 in dividends plus one-fifth Chemours at USD 5.36 with 0.58 in dividends per Chemours share.',
    [marks[cc][2],sec+'30554/000119312516618415/d125888ddefm14a.htm',sec+'1627223/000162722316000066/cc-20151231x10k.htm'])
add(d15,d16,63.40,'2015-12-18','2015-12-21',price(d16)+4*.38,
    'End USD 73.40 plus four USD 0.38 dividends.',[annual])
add(d16,d17,74.89,'2016-12-15','2016-12-16',3*.38+1.282*(price(d17)+.38),
    'Three USD 0.38 dividends, then 1.282 DWDP shares at year-end USD 71.22 plus USD 0.38 per DWDP share.',
    [annual,sec+'1666700/000119312517274834/d426905dex991.htm',sec+'1666700/000166670020000006/dupont201910-k.htm'])
(base/'panel.json').write_text(json.dumps(panel,indent=2)+'\n')
