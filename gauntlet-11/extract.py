from inputs import get,save,Path
import hashlib
def extract(src):
 paths=['audit.json.gz','sec/panel.json.gz','invest/data.json.gz']
 a,p,i=[get(src/k)for k in paths]
 fields='cik y annual lag filed end entry stop exit ticker label industry s m g cap value mom low factor virgin'.split()
 rows=[{k:x[k] for k in fields}for x in a]
 ids={r['cik']for r in a}
 save('panel.json.gz',dict(cohort=rows,accounts=[x for x in p if x['cik'] in ids],cash={x['annual']:i[x['annual']]for x in a},sha256={k:hashlib.sha256((src/k).read_bytes()).hexdigest()for k in paths}))
if __name__=='__main__':extract(Path(__import__('sys').argv[1]))
