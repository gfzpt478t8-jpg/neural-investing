"""Reconcile targeted quarterly SEC tags and reported debt components."""
import sys,json,re
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here.parent/'extraction'))
from fetch import read,cached
import statements as st
from panel import make
out={}
base=read(here.parent/'extra_facts.json')
def load(c):
    return read(cached(c))
def instant(data,tag,y):
    a=[dict(tag=tag,end=r['end'],accn=r['accn'],filed=r['filed'],value=r['val']/1e6) for r in data['facts']['us-gaap'][tag]['units']['USD'] if r['end']==f'{y}-09-30' and r['form']=='10-Q' and r['filed']<=f'{y}-12-20']
    assert len(a)==1;return a[0]
for y,z in read(here/'gm.json').items():
    rows=z['rows']
    debt=[]
    for p in ('Short-term debt and current portion','Long-term debt'):
        i=next(i for i,s in enumerate(rows) if s.startswith(p))
        for j,k in enumerate(['Automotive','GM Financial'],1):
            t=rows[i+j];assert t.startswith(k)
            debt.append(int(re.findall(r'[0-9,]+',t)[-2].replace(',','')))
    out[y+'-GM']=dict(debt=sum(debt),end=z['end'],filed=z['filed'],bridgeNote='Consolidated current and noncurrent automotive and captive finance debt. Finance debt supported by receivables and leases.',bridgeEvidence={k:v for k,v in z.items() if k!='rows'}|dict(components=debt))
v=load(1014473)
for y in range(2014,2024):
    k=f'{y}-VRSN'
    a=base[k]['provenance']['debt'][:]
    if y==2014:
        a.append(dict(tag='Senior notes',accn='0001014473-14-000052',value=750,filed='2014-10-23',url='https://www.sec.gov/Archives/edgar/data/1014473/000101447314000052/vrsn-2014930x10q.htm'))
    else:a.append(instant(v,'SeniorLongTermNotes',y))
    out[k]=dict(debt=sum(r['value']for r in a),end=f'{y}-09-30',filed=max(r['filed']for r in a),bridgeEvidence=a,bridgeNote='Senior notes plus current convertible debt where outstanding.')
st.TAGS.update(['SalesRevenueGoodsNet','HealthCareOrganizationRevenue'])
for ticker,c in [('USG',757011),('DVA',927066)]:
    data=load(c)
    obs=st.extract(data)
    for r in obs:
        if r['tag']=='HealthCareOrganizationRevenue':r['tag']='SalesRevenueServicesNet'
    for y in range(2014,2019):
        key=f'{y}-{ticker}'
        row=make([r.copy() for r in obs],y,ticker,c)
        a={k:row[k]for k in ('sales','prior_sales','ebit','end','prior_end','filed','cash','debt','minority','shares','shares_basis','future3_sales','future3_ebit','future3_end')}
        b={k:v for k,v in row['provenance'].items()if not k.startswith('future')}
        b['laterOutcome']={k:v for k,v in row['provenance'].items()if k.startswith('future3')}
        note=''
        if ticker=='DVA':
            note='HealthCareOrganizationRevenue before ASC 606. Current and noncurrent debt including leases.'
            for r in b['sales']+b['prior_sales']:
                if r['tag']=='SalesRevenueServicesNet':r['tag']='HealthCareOrganizationRevenue'
            b['debt']=[instant(data,t,y)for t in ('LongTermDebtAndCapitalLeaseObligations','LongTermDebtAndCapitalLeaseObligationsCurrent')]
            a['debt']=sum(x['value']for x in b['debt'])
            if y==2018:
                prior=[r|dict(tag='HealthCareOrganizationRevenue') for r in obs if r['tag']=='SalesRevenueServicesNet' and r['filed']=='2018-02-23' and 85<=r.get('n',0)<=95 and '2016-10-01'<=r['start']<='2017-07-01']
                assert len(prior)==4
                a['prior_sales']=sum(x['value']for x in prior)
                a['prior_end']='2017-09-30'
                b['prior_sales']=prior
                note+=' Recast 2016 Q4 through 2017 Q3 from FY2017 10-K.'
        else:
            note='SalesRevenueGoodsNet before ASC 606.'
            b['debt']=[instant(data,'LongTermDebt',y)]
            a['debt']=b['debt'][0]['value']
            if y==2016:
                b['recast']=dict(accn='0000757011-16-000219',filed='2016-11-01',url='https://www.sec.gov/Archives/edgar/data/757011/000075701116000219/ex_991x1112016x8-k.htm',sales=[718,2283],ebit=[94,335])
                a.update(sales=3001.,ebit=429.,filed='2016-11-01',prior_sales=out['2015-USG']['sales'])
                b['prior_sales']=out['2015-USG']['bridgeEvidence']['sales']
                b.pop('sales');b.pop('ebit')
                note+=' Exhibit 99.1 recast Q4 2015 + YTD 2016. Prior TTM as originally reported includes L&W Supply, hence a scope break. September balance sheet predates sale.'
        assert a['end']==f'{y}-09-30'
        out[key]=a|dict(bridgeNote=note,bridgeEvidence=b)
for k in ('2014-DVA','2015-DVA','2014-USG','2015-USG'):
    later=out[str(int(k[:4])+3)+k[4:]]
    for t in ('sales','ebit'):
        out[k]['future3_'+t]=later[t]
        out[k]['bridgeEvidence']['laterOutcome']['future3_'+t]=later['bridgeEvidence'][t]
out.update(read(here/'snow.json'))
for k,z in sorted(out.items()):
    assert z['filed']<=k[:4]+'-12-20'
    print(k,[round(z[j],3)if z.get(j)!=None else '-'for j in ['sales','ebit','prior_sales','cash','debt','shares']])
(here/'bridges.json').write_text(json.dumps(out,indent=1))
