"""Reported 10-Q values parsed or manually transcribed in USD millions."""
from show import *
# Non-core assets include unrestricted cash, liquid securities and select separate investments.
# Debt includes identified finance leases. Operating leases stay in operating costs.
cash_debt={
'SNOW':([935.217,2955.613,1211.858],[],0),'META':([14496,43579],[579],0),
'UBER':([6482,12239,971],[27,9279],354),'MSFT':([19165,111450],[3249,50039,13548],0),
'PTON':([612.6,311.6],[838.2],0),'OPEN':([1358.775,481.051],[4049.812,1367.989,952.415,19.728],0),
'U':([755.429,524.969],[],0),'ZM':([1322.435,4095.52],[],0),'CRWD':([1907.508],[739.145],11.388),
'RBLX':([1925.559],[],12.114),'PATH':([1776.417,102.009,13.079],[],0),
'OKTA':([372.372,2109.687],[15.956,1793.97],0),'CFLT':([582.697,448.245],[],0),
'AMZN':([29944,49044],[1000,50055,24519],0),'CPNG':([3928.568],[168.052,385.888,169.333],0),
'XM':([589.946],[504.564],0),'BKNG':([11643,522,3283],[1158,9876],0),
'TOST':([1301.619],[],0),'ME':([701.05],[],0),'DUOL':([549.44],[],0),
'CCCS':([160.465],[8,780.218],14.179)}
if __name__=='__main__':
 out={}
 for s,(cash,debt,minority) in cash_debt.items():
    a=text(s)
    n=[int(v.replace(',','')) for v in re.findall(r'\b[0-9]{1,3}(?:,[0-9]{3}){2,3}\b',a[:3900])]
    if s=='SNOW':n=[306300000]
    if s=='XM':assert n[0]==sum(n[1:]);n=n[:1]
    assert n
    out[s]=dict(cover_shares=n,cash_investments=cash,debt=debt,minority=minority,url=(dest/(s+'.url')).read_text().strip())
    print(s,sum(n)/1e6)
 json.dump(out,open('balances.json','w'),indent=2)
