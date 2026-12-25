"""Exploratory recalibration after observing aggregate coverage. No pristine holdout."""
from cohort import *
def residual(s,target):
    r=json.load(open(f'data/{s}-revenue.json'))['rows']
    i=next(i for i,v in enumerate(r) if v[1]==target)
    x=np.array([[v[3] for v in r[i-3:i]]],float)
    g,sd,_=features(x)[0]
    return abs(np.log(r[i][3]/x[0,-1])-g),sd
d=json.load(open('history.json'))['detail']
def obs(years):
    return {(s,row['target_date']):(*residual(s,row['target_date']),row['target_filing']) for year in years for s,row in d[f'{year}-12-31'].items()}
train=obs([2019,2020]); test=obs([2022,2024])
train={k:v for k,v in train.items() if v[2]<="2022-12-31"}
assert not train.keys()&test.keys() and max(r[2] for r in train.values())<='2022-12-31'
z=1.6448536269514729
q=np.quantile([a/b for a,b,_ in train.values()],.9,method='higher')
def summary(c):
    widths=np.array([b*c for a,b,_ in test.values()])
    return dict(hits=int(sum(a<=c*b for a,b,_ in test.values())),n=len(test),median_full_log_width=np.median(widths)*2)
out=dict(early=len(train),scale=q/z,original=summary(z),rescaled=summary(q))
print(out)
Path('calibration.json').write_text(json.dumps(out,indent=2))
