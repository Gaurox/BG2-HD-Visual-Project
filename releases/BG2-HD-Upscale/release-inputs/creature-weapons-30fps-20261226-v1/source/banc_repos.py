"""repos, marche... : pose du milieu cachee, ancien procede (moyenne de contours) contre geste 3D"""
import sys,numpy as np,random,collections; sys.path.append('C:/Users/Adrien/AppData/Local/Temp/claude/s/369348734081/scratchpad')
from concurrent.futures import ProcessPoolExecutor
import lames,rot,natif,geste,geste3d as g3,creature_interp_30fps as rec
from scipy import ndimage
def score(p,g):
    if not p.any(): return 0.,0.
    dg=ndimage.distance_transform_edt(~g); dp=ndimage.distance_transform_edt(~p); r=(dp[g]<=3).mean(); q=(dg[p]<=3).mean(); return (2*q*r/(q+r) if q+r else 0.),p.sum()/g.sum()
def job(a):
    z,w,act=a; ref=f'WQ{z}{w}{act}'; r=lames.load(ref); fr=r['frames']; nat,_,_=natif.cycles(ref,r); T=geste.table(*a); D=g3.dirs(*a); rho=g3.prise(fr,D,nat,range(0,len(nat),5)); J=[]; rnd=random.Random(ref)
    for c,cy in enumerate(nat):
        d=[s for s in range(len(cy)) if s==0 or cy[s]!=cy[s-1]]
        J+=[(c,*[d[i+j] if 0<=i+j<len(d) else None for j in range(-1,4)]) for i in range(len(d)-2)]
    rnd.shuffle(J); out=[]
    for c,p,i,m,k,q in J:
        if len(out)>=25: break
        cy=nat[c]; A,M,B=(rot.place(fr[cy[s]])[0]>=2 for s in(i,m,k))
        if min(A.sum(),M.sum(),B.sum())<40 or any(T[c][s] is None for s in(i,m,k)): continue
        o=g3.draw(fr,D,cy,c,rho,i,k,p,q,.5,T=T[c])
        if o is None: continue
        N=geste.canvas(o[0],o[2])>=2; y,x=np.nonzero(A|M|B|N); e=(slice(max(0,y.min()-4),y.max()+5),slice(max(0,x.min()-4),x.max()+5)); O=(rec.sdf(A[e])+rec.sdf(B[e]))<0; out.append((c//9,*score(O,M[e]),*score(N[e],M[e]),(A&B).sum()/A.sum()))
    return w,out
if __name__=='__main__':
    J=[(z,w,a) for z in 'SMNL' for w in('S0','S3','SC','DD','AX','FL','FS') for a in('G1','OG1')]+[(z,w,'G1') for z in 'SMNL' for w in('SP','HB','S2')]
    with ProcessPoolExecutor(5) as e: R=[(w,*x) for w,o in e.map(job,J) for x in o]
    def L(n,v): v=np.array([x[2:] for x in v]); print(f'{n:14}{len(v):5} | ancien {v[:,0].mean():.2f} nouveau {v[:,2].mean():.2f} | perdue>50% {(v[:,1]<.5).mean():.0%} -> {(v[:,3]<.5).mean():.0%}')
    L('TOTAL',R); [L('groupe '+str(g),[x for x in R if x[1]==g]) for g in range(11)]; [L(w,[x for x in R if x[0]==w]) for w in sorted({x[0] for x in R})]
    L('presque fixe',[x for x in R if x[-1]>.6]); L('mobile',[x for x in R if x[-1]<=.3])
