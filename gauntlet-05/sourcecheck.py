import json,subprocess
from lxml import html
for t,s in [('TMUS','tmus-20240930'),('VRSN','vrsn-20240930'),('POOL','pool-20240930'),('HEI-A','hei-20241031'),('DHR','dhr-20260925')]:
 a=json.load(open('statements.json'))[('2026'if t=='DHR'else'2024')+'-'+t]
 f=a['provenance']['sales'];acc=(f[1]if len(f)>1 else f[0])['accn'];url='https://www.sec.gov/Archives/edgar/data/'+a['cik']+'/'+acc.replace('-','')+'/'+s+'.htm'
 x=subprocess.run(['curl','-LsS','--max-time','15',url],capture_output=True).stdout
 print(t,url,len(x))
 try:
    for el in html.fromstring(x).xpath('//table'):
        q=' '.join(el.text_content().split())
        if 'total assets' in q.lower()and 'liabilities' in q.lower() and 'cash' in q.lower():
            print(q[:1720]);break
 except:pass
