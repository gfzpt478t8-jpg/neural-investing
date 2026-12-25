"""Check whether financial debt is separately disclosed in the primary statements."""
import json,re,subprocess
from pathlib import Path
from lxml import html
root=Path(__file__).resolve().parent
def source(url):
 p=Path('/tmp/'+url.split('/')[-1])
 if not p.exists():subprocess.run(['curl','-sSfL','--max-time','35',url,'-o',str(p)],check=True)
 doc=html.fromstring(p.read_text().split('</DOCUMENT>')[0])
 return doc,' '.join(' '.join(doc.itertext()).split())
def run():
    result={}
    for y,accn,fd in [('2021','0001640147-21-000271','2021-12-03'),('2023','0001640147-23-000260','2023-12-01')]:
        url='https://www.sec.gov/Archives/edgar/data/1640147/'+accn.replace('-','')+'/snow-'+y+'1031.htm'
        doc,text=source(url)
        assert not re.search(r'finance lease|outstanding debt|borrowings|indebtedness',text,re.I)
        for t in doc.xpath('//table'):
            s=' '.join(' '.join(t.itertext()).split())
            if 'Total liabilities' in s and 'Total assets' in s:
                tx=s[s.index('Current liabilities:'):s.index('Total liabilities')+37].rstrip(' C')
                assert not re.search(r'debt|notes payable|finance lease',tx,re.I)
                result[y+'-SNOW']=dict(debt=0.,filed=fd,end=y+'-10-31',bridgeNote='No separately reported financial debt. Operating lease liabilities excluded. Other liabilities may include immaterial financing.',bridgeEvidence=dict(url=url,accn=accn,liabilities=tx))
                break
        assert y+'-SNOW' in result
    (root/'snow.json').write_text(json.dumps(result,indent=1))
    url='https://www.sec.gov/Archives/edgar/data/1570585/000157058516000860/0001570585-16-000860.txt'
    _,s=source(url)
    assert 'Liberty Global Shares and the LiLAC Shares are tracking shares' in s
    lines=s[s.index('The number of outstanding ordinary shares'):s.index('LIBERTY GLOBAL PLC TABLE OF CONTENTS')]
    amounts=re.findall(r'\d{1,3}(?:,\d{3})+',lines)
    assert len(amounts)==6
    (root/'tracker.json').write_text(json.dumps(dict(url=url,accn='0001570585-16-000860',filed='2016-11-03',asof='2016-10-27',classes='A B C',libertyGlobalShares=amounts[:3],lilacShares=amounts[3:],reason='LBTYA only prices Liberty Global tracking shares. Consolidated company also includes LiLAC.'),indent=1))
if __name__=='__main__':run()
