"""Narrow quarterly outlook patterns. Rebuild supplement with python parse.py <SEC-cache>."""
from pathlib import Path
from statistics import mean
from hashlib import sha256
import re,sys,json
from replay import write
cache=Path(sys.argv[1])
def parse(t,s):
    def get(pat,factor=1):
        m=re.search(pat,s,re.I)
        return round(mean(float(n.replace(',','')) for n in m.groups())*factor,6) if m else None
    million=r'\$ *([\d.,]+) million (?:-|to) \$ *([\d.,]+) million'
    billion=r'\$ *([\d.]+) billion (?:-|to) \$ *([\d.]+) billion'
    if t=='AMAT':
        v=get(r'(?:Net sales|(?:Net )?revenue) \$ *(\d,\d{3}) (?:\$ )?\d,\d{3} .{0,52}?(?:Cost of products|Gross margin)')
        g=get(r'expects net (?:sales|revenue) to be in the range of '+billion,1000)or get(r'expects net (?:sales|revenue) to be approximately \$([\d.]+) billion, plus or minus',1000)or get(r'Total (?:net )?revenue \$ *(\d,\d{3}) \+/-')
    elif t=='NTAP':
        v=get(r'net revenues? \$ *(\d,\d{3}(?:\.\d+)?) \$ *\d,\d{3}')
        g=get(r'(?:Total |net )?revenues? (?:is|are) expected to be in the range of:? '+billion,1000)
    elif t=='FFIV':
        v=get(r'net revenues products.{12,156}?total (\d{3},\d{3}) ',.001)or get(r'net revenues \$ *(\d{3},\d{3}) ',.001)
        g=get(r'revenue (?:target of|goal of|in the range of|in a range of|of) '+million)
    elif t=='TER':
        v=get(r'net revenues \$ *([\d,]{7,9}) ',.001)
        g=get(r'revenue (?:guidance:|of) '+million)
    elif t=='QRVO':
        v=get(r'Revenue \$ *([\d,]{7,9}) \$ *[\d,]+',.001)
        g=None
        if 'non-gaap expectations' not in s.lower():
            for scale,unit,pattern in [(1,'million',million),(1000,'billion',billion)]:
                g=get(r'quarterly revenue (?:of|in the range of) '+pattern,scale)or get(r'quarterly revenue of approximately \$([\d.]+) '+unit+r', plus or minus',scale)
                if g:break
    elif t=='MCHP':
        v=get(r'Net sales \$ *([\d,.]+) \$ [\d.,]+ .{0,38}?Cost of sales')
        if v and v>=100000:v/=1000
        prefix=r'Consolidated Guidance Net Sales '
        g=get(prefix+r'\$([\d.]+) to \$([\d.]+) billion',1000)or get(prefix+r'\$([\d.]+) to \$([\d.]+) million')or get(prefix+billion,1000)or get(prefix+million)
        m=re.search(prefix+r'\$([\d.]+) million to \$([\d.]+) billion',s,re.I)
        if m:g=round((float(m[1])+1000*float(m[2]))/2,6)
    elif t=='ON':
        v=get(r'Revenues? \$ *([\d.,]+) \$ [\d.,]+')
        g=get(r'Revenue \$([\d,]+) to \$([\d,]+) million')
    elif t=='JNPR':
        v=get(r'Total net revenues \$? *([\d.,]+) [\d.,]+')
        g=get(r'Revenues? will be approximately \$([\d,]+) million, plus or minus')or get(r'Revenues? will be in the range of '+million)
    elif t=='LRCX':
        v=get(r'Revenue \$ *([\d,]{7,9}) \$ *[\d,]+',.001)
        g=get(r'Revenue (?:of approximately )?\$ *([\d.]+) Billion (?:\+/-|plus or minus)',1000)
    elif t=='ADI':
        v=get(r'Revenue \$ *([\d,]{7,9}) \$ *[\d,]+',.001)
        g=get(r'Revenue of \$ *([\d.]+) billion, \+/-',1000)or get(r'Revenue \$([\d.]+)B to \$([\d.]+)B',1000)or get(r'Revenue \$([\d.]+) to \$([\d.]+) million')or get(r'revenue.{0,25}to be in the range of '+million)or get(r'revenue.{0,25}to be in the range of '+billion,1000)
    else:return None,None
    return v,g

def extract(r):
    a=r['accession']
    if r['ticker']in ('MCHP','QRVO') and r['filed']<'2020':return
    if r['ticker']=='ON' and r['filed'][:7] in ('2016-11','2017-05'):return
    if r['ticker']=='ADI' and r['filed'][:7] in ('2017-05','2021-11'):return
    path=cache/(a+'.json')
    if not path.exists():return
    name,text=json.loads(path.read_text())[0]
    v,g=parse(r['ticker'],text.replace('–','-').replace('—','-'))
    if not v:return
    return dict(r,status='quarter',date=r['filed'],report_date=r['date'],actual=v,mid=g,exhibit=name,sha256=sha256((cache/(a+'.txt')).read_bytes()).hexdigest())

rows=[x for r in json.loads((cache/'index.json').read_text())if (x:=extract(r))]
write('supplement.json.gz',rows)
