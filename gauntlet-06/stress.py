"""Diagnostic attribution using the prior issuer-specific capital assumptions."""
from market import *
def main():
    data=read('securities')
    params={(n,r['key']):r['params'] for n in names[:2]for r in read('baseline/'+n)['rows']}
    data=[r for r in data if r['group']!='berkshire']
    obs,_=panel();out={}
    for y in range(2014,2025):
        a=[r for r in data if r['y']==y]
        p=Peers(obs,y);b,v,l=p.draws(a)
        for i,r in enumerate(a):
            f=params[r['group'],r['key']];m,g,mt,lt,h,w,r0=f[:7]
            assert abs(w-r['w'])<1e-10
            G=np.clip(v[i,:,0],-.45,.85);M=np.clip(v[i,:,1],-.4,.8)
            vals=valuation(m,G,M,np.exp(lt),h,w,r0)*r['s']/r['ev']
            r['score']=float(np.mean(vals>1));r['scoreTie']=float(np.median(vals))
    for g in names[:2]:
        rows=[r for r in data if r['group']==g]
        out[g]=compare(rows)['stats']['score']
    save('capital',out);print(out)
if __name__=='__main__':main()
