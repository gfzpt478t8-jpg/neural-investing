"""Recalculate the eight event returns from the selected 13F and FTD observations."""
import json
from pathlib import Path
from math import prod

base = Path(__file__).parent
records = json.loads((base / 'extracts.json').read_text())
marks = records['state_street_usd_thousands_shares']
quotes = records['ftd_previous_close'] | {'close'+k:v for k,v in records['plotly_close'].items()}
agn, original, dow, htz, abbv = 'G0177J108','018490102','260543103','42805T105','00287Y109'
sec = 'https://www.sec.gov/Archives/edgar/data/'
dividends = ['https://www.investing.com/equities/actavis-dividends', 'https://a2-finance.com/en/issuers/allergan/dividends',
             'https://allergan-web-cdn-prod.azureedge.net/actavis/actavis/media/allerganinvestors/financial-information/proxy-materials/2018_10-k.pdf#page=162']
panel = {}

def add(cusip, day, settlement, note, urls, successor=None, cash=0., ratio=1.,
        dividend=0., reinvest=(), other_distributions=()):
    year = int(settlement.removeprefix("close")[:4])
    signal, source = quotes[settlement+'-'+cusip]
    begin, n, start_url = marks[str(year)+cusip]
    end, m, end_url = marks[str(year+1)+(successor or cusip)]
    entry, exit_price = round(1000*begin/n,2), round(1000*end/m,2)
    prices = [quotes[date+'-'+cusip] for date in reinvest]
    distributions = [(dividend, p) for p,_ in prices]+list(other_distributions)
    units = ratio*prod(1+d/p for d,p in distributions)
    panel[f'{year}-{cusip}'] = dict(
        factor=(cash+units*exit_price)/entry, price=signal, date=f'{year}-12-{day}',
        notes=f'State Street 13F year-end marks rounded to cents: USD {entry:.2f} to {exit_price:.2f}. '+note,
        sources=[source,start_url,end_url,*urls,*[u for _,u in prices]])

add(original,19,'20141222','March 17 takeover. Hold 0.3683 Actavis (later Allergan plc) shares, $129.22 cash and $0.05 declared dividend at zero interest.',
    [sec+'1336528/000119312515101710/d897089dsc13da.htm',sec+'850693/000119312515033813/d864593dex991.htm'],
    successor=agn,cash=129.22+.05,ratio=.3683)
add(htz,19,'20141222','Hertz before the 2016 separation. No 2015 dividends.',[sec+'1364479/000136447917000008/herc2016form10-k.htm'])
add(agn,18,'20151221','No ordinary dividend in 2016.',[sec+'1578845/000156459017002433/agn-10k_20161231.htm'])
add(dow,16,'20151217','Original Dow Chemical. Four $0.46 dividends reinvested at ex-date closes.',
    ['https://s23.q4cdn.com/981382065/files/doc_financials/historical_information/Dow-Dividend-History-2004-2017.pdf',sec+'29915/000002991517000011/dow201610k.htm'],
    dividend=.46,reinvest=['20160330','20160629','20160929','20161227'])
add(agn,20,'close20161220','Four $0.70 dividends reinvested at ex-date closes.',dividends,
    dividend=.70,reinvest=['20170227','20170517','close20170816','20171117'])
add(agn,20,'close20171220','Four $0.72 dividends reinvested at ex-date closes except November, approximated with November 12.',dividends,
    dividend=.72,reinvest=['20180228','20180518','20180817','20181113'])
quotes['20181221-'+agn]=[135.63,'https://www.sec.gov/files/data/fails-deliver-data/cnsfails201812b.zip']
add(agn,20,'20181221','Four $0.74 dividends held as cash.',[sec+'1578845/000156459020005038/agn-10k_20191231.htm'],cash=.74*4)
add(agn,20,'20191223','Hold the $0.74 AGN dividend and $120.30 takeover payment at zero interest. Hold 0.866 ABBV shares from May 8 and reinvest both $1.18 dividends at July 14 and October 14 closes.',
    [sec+'1551152/000155115222000007/R49.htm',
     'https://news.abbvie.com/2020-01-24-Allergan-Declares-First-Quarter-2020-Cash-Dividend-of-0-74-Per-Ordinary-Share',
     'https://query1.finance.yahoo.com/v8/finance/chart/ABBV?period1=1588291200&period2=1609632000&interval=1d&events=div%2Csplits'],
    successor=abbv,cash=120.30+.74,ratio=.866,other_distributions=[(1.18,98.87),(1.18,86.07)])
(base/'panel.json').write_text(json.dumps(panel,indent=2)+'\n')
