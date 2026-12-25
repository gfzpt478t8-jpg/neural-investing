from inputs import pieces
import json
from pathlib import Path
def read(n):return json.loads(Path(n+'.json').read_text())
def save(n,x):Path(n+'.json').write_text(json.dumps(x,indent=2,allow_nan=False))
def build():
    data=read('edgar'); balance=read('balances'); prior=read('prior'); spots=read('price/prices')
    policy=read('policy')
    panel={};outcomes={}
    for s,d in data.items():
        b=balance[s];p=spots[s];cut=p['date']
        end=max(r['end'] for r in d['sales'] if r['filed']<=cut)
        api=[] if s=='META' else read('api/'+s+'-quarterly')['rows']
        q=next((v for v in api if v['end']==end and v.get('filedDate','9999')<=cut),None)
        current=min([r for r in d['sales'] if r['end']==end and r['filed']<=cut],key=lambda r:r['days'])
        if s!='META':
            assert q and q['unit']=='USD' and q['value']/1e6==current['value'] and q['filingId']==current['accn']
        values={}
        for k,r in d.items():
            f,y,o=pieces(r,cut,end)
            if f is None:
                z=prior[s]
                f=dict(value=z[k],end=z['end'],filed=z['filed'],url=z['url'])
            assert max(a['filed'] for a in [f,y,o])<=cut
            if k=='sales':
                growth=y['value']/o['value']-1
                # Use normalized annual when it is available and agrees with the filing.
                if s!='META':
                    ann=next((x for x in read('api/'+s+'-annual')['rows'] if x['end']==f['end'] and x.get('filedDate','9999')<=cut),None)
                    if ann:
                        assert abs(f['value']-ann['value']/1e6)<1e-6
                        f['value']=ann['value']/1e6
                if q:
                    y=dict(y); y['value']=(y['value']-current['value'])+q['value']/1e6
            values[k]=[f,y,o]
        def ttm(a):return a[0]['value']+a[1]['value']-a[2]['value']
        sales=ttm(values['sales']);ebit=ttm(values['ebit'])
        sh=sum(b['cover_shares'])/1e6
        cap=p['price']*sh
        debt=sum(b['debt'])+b['minority']-sum(b['cash_investments'])
        margin,turn=policy.get(s,policy['software'])
        panel[s]=dict(period=end,filed=current['filed'],source='financeapis.dev + SEC' if q else 'SEC only',url=b['url'],
                    pieces=values,price=p['price'],date=cut,shares=sh,cap=cap,net=debt,ev=cap+debt,sales=sales,
                    m0=ebit/sales,yoy=growth,g=max(-.1,min(.35,.5*growth+.025)),margin=margin,turn=turn)
        later='2022'+end[4:]
        obs=pieces(d['sales'],'2023-06-30',later)
        assert all(obs)
        vals=sorted([x for x in d['sales'] if 350<x['days']<380 and x['filed']<=cut],key=lambda x:x['end'])
        trend=None
        if len(vals)>=3 and int(vals[-1]['end'][:4])-int(vals[-3]['end'][:4])==2:
            trend=(vals[-1]['value']/vals[-3]['value'])**.5-1
        outcomes[s]=dict(realized=ttm(obs)/sales-1,parts=obs,trend=trend)
    assert len(panel)==21 and not set(panel)&set(policy['excluded'])
    save('panel',panel);save('future',outcomes)
if __name__=='__main__':build()
