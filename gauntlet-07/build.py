from sensitivity import *
def main():
    data=read('scores');d=read('results')
    d['broad']=read('broad/results');d['tests']=read('sensitivity');d['rows']={}
    allrows=once(data);seen={(v['y'],v['cik'])for v in data if v['group']!='fundsmith'}
    fresh=[r.copy()for r in data if r['group']=='fundsmith' and (r['y'],r['cik']) not in seen]
    for y in range(2015,2026):rank([v for v in fresh if v['year']==y])
    for g,panel in d['groups'].items():
        rows=allrows if g=='once'else fresh if g=='new'else [r for r in data if r['group']==g]
        fields='year ticker cheap warning countQ countD optimistic lowDebt combined business durability forecast need m M marginGap roic incremental conversion grossFloor delta trend deleveraging gHat'.split()
        d['rows'][g]=[{k:v[k]for k in fields}|dict(net=net([v]))for v in rows]
        for x in panel['annual']:
            for k in methods:
                if k not in ('combined','lowDebt'):del x[k]
        for k in ['gap','cheap']:del panel[k]['years']
    payload=json.dumps(d,separators=(',',':'),allow_nan=False).replace('<',r'\u003c')
    Path('Neural-Investing-07.html').write_text(Path('view.html').read_text().replace('/*DATA*/',payload))
if __name__=='__main__':main()
