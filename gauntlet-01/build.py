from models import *
from cohort import cohort,Path,json
def load(s):return json.load(open(s+'.json'))
def render():
    model=neural.fit(GRID,reference()(GRID))
    vals=load('values')
    rows=[]
    for s,a in cohort()[0].items():
        d=load('data/'+s+'-revenue')
        rows.append([d['name'],int(d['cik']),a[-1][1],a[-1][2],a[-1][5]])
    data=dict(v=vals,b=load('benchmark'),w=load('walk/results'),c=load('challenger'),m=load('margins'),
              hist=load('history')['summary'],r=load('research'),co=rows,weights=[v.tolist() for v in model])
    src=Path('view.html').read_text().replace('/*PAYLOAD*/',json.dumps(data,separators=(',',':')).replace('</','<\\/'))
    Path('Neural-Investing-01.html').write_text(src)
if __name__=='__main__': render()
