"""ecart entre l'axe commun et l'axe propre de chaque arme (poses allongees seulement)"""
import natif,lames,geste,numpy as np,collections,sys
from concurrent.futures import ProcessPoolExecutor
def ax(f):
    I=f['I']; y,x=np.nonzero(I>=2)
    if len(x)<40: return None
    p=np.stack([x,y],1).astype(float); p-=p.mean(0); u,s,v=np.linalg.svd(p,full_matrices=False); return np.degrees(np.arctan2(v[0][1],v[0][0])),1-s[1]/s[0]
def job(a):
    z,w,act=a; ref=f'WQ{z}{w}{act}'; r=lames.load(ref); nat,_,_=natif.cycles(ref,r); T=geste.table(z,w,act); A={}; bad=collections.Counter(); n=0; none=0
    for c,cy in enumerate(nat):
        for s,k in enumerate(cy):
            if k not in A: A[k]=ax(r['frames'][k])
            if A[k] is None or A[k][1]<.75: continue
            if s>=len(T[c]) or T[c][s] is None: none+=1; continue
            n+=1; d=abs((A[k][0]-T[c][s]['th']+90)%180-90); bad[c//9]+=d>25
    return ref,n,none,sum(bad.values()),dict(bad)
if __name__=='__main__':
    W1=['S0','S3','SC','SS','DD','AX','MC','CL','WH','F2','FS']; W2=['GS','HB','S2','SP','QS']
    J=[(z,w,a) for z in 'SMNL' for w in W1 for a in('G1','OG1','A1','A5','OA8')]+[(z,w,a) for z in 'SMNL' for w in W2 for a in('G1','A2')]
    tot=[0,0]
    with ProcessPoolExecutor(12) as e:
        for r in e.map(job,J):
            tot[0]+=r[1]; tot[1]+=r[3]
            if r[3]>.04*max(r[1],1) or r[2]>5: print(*r)
    print(tot)
