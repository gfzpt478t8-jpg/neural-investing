"""Score a historical cutoff or new input rows without any price or earnings outcomes.
python3 predict.py 2024-01-01. For new rows use --input rows.json, a list of {t,n,wins,last,x}.
x contains only the lagged fields named by fit.json, except rate and previous.
"""
from inputs import get
import argparse,math,json

def predict(row,fit,name='engine'):
 m=fit[name];n=row['n']
 base=(row['wins']+4*fit['prior'])/(n+4)
 x={**row['x'],'rate':base if n else None,'previous':row['last']}
 delta={}
 for i,k in enumerate(m['fields']):
  v=x[k]
  if v is None:
   delta[k]=m['coefficients'][i+len(m['fields'])]
  else:
   v=min(m['high'][i],max(m['low'][i],v))
   delta[k]=m['coefficients'][i]*(v-m['center'][i])/m['scale'][i]
 p=1/(1+math.exp(-m['intercept']-sum(delta.values())))
 return dict(t=row['t'],probability=p,history=base,logOddsContributions=delta)
if __name__=='__main__':
 parser=argparse.ArgumentParser()
 parser.add_argument('cutoff',nargs='?')
 parser.add_argument('--input')
 parser.add_argument('--explain',action='store_true')
 args=parser.parse_args()
 if bool(args.cutoff)==bool(args.input):parser.error('Provide either a quarterly cutoff or an input file.')
 rows=get(args.input)if args.input else [r for r in get('panel.json.gz')if r['cut']==args.cutoff and not r['train']]
 if not rows:parser.error('Empty quarter. Use YYYY-01-01, YYYY-04-01, YYYY-07-01 or YYYY-10-01.')
 fit=get('fit.json')
 out=sorted([predict(r,fit)for r in rows],key=lambda r:(-r['probability'],r['t']))
 for j,r in enumerate(out):
  if not args.explain:r.pop('logOddsContributions')
  print(json.dumps(dict(**r,rank=j+1,top=j<len(out)//5),allow_nan=False))
