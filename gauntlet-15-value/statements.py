"""Fetch annual consolidated US-GAAP facts using G09's SEC archive parser."""
from pathlib import Path
import sys
from concurrent.futures import ThreadPoolExecutor
P=Path(__file__).resolve().parent
G=P.parent/'gauntlet-09'
sys.path.insert(0,str(G/'invest'))
import fetch as f

def run():
    f.tmp=P.parent/'cache15'/'annual'
    f.tmp.mkdir(parents=True,exist_ok=True)
    f.stock.update(['AssetsCurrent','PreferredStockValue'])
    f.flows.update('NetIncomeLoss ProfitLoss NetIncomeLossAvailableToCommonStockholdersBasic PaymentsForRepurchaseOfCommonStock ProceedsFromIssuanceOfCommonStock'.split())
    pool=f.load(G/'sec/panel.json.gz')
    names=f.load(G/'universe.json.gz')
    needed=set()
    by={}
    for x in pool:by.setdefault(x['cik'],[]).append(x)
    for r in names:
        y=r['y']
        valid=[x for x in by.get(r['cik'],[]) if x['filed']<=f'{y}-12-20' and x['end']>=f'{y-1}-09-26']
        if valid:needed.add(max(valid,key=lambda x:(x['end'],x['filed']))['id'])
    for r in f.load(P/'april.json.gz'):
        valid=[x for x in by.get(r['cik'],[]) if x['filed']<r['entry'] and x['end']>=str(r['y'])+'-01-30']
        if valid:needed.add(max(valid,key=lambda x:(x['end'],x['filed']))['id'])
    f.selected={r['id']:{k:r[k] for k in ('cik','end','filed')} for r in pool if r['id'] in needed}
    qs=sorted(set(map(f.group,f.selected.values())),key=lambda s:(s[-1]!='1',s))
    for q in qs:
        dst=f.tmp/(q+'.json.gz')
        if dst.exists() and not {a for a,r in f.selected.items() if f.group(r)==q}<=f.load(dst)['facts'].keys():
            dst.unlink()
    with ThreadPoolExecutor(5) as executor:
        tasks={k:executor.submit(f.pull,k) for k in qs}
        for k,t in tasks.items():
            t.result()
    f.save(P/'annual.json.gz',{q:f.load(f.tmp/(q+'.json.gz')) for q in qs})

if __name__=='__main__':run()
