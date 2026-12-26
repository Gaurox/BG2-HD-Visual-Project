"""Armes des monstres : recalage rigide (rotation + translation) entre les deux poses natives, seulement pour les images creees perdues. GPU. -> recal-m.pkl {(reg):{(a,b):(rad,dx,dy,ox,oy,score)}}"""
import sys; sys.path.append("C:/Users/Adrien/AppData/Local/Temp/claude/s/369348734081/scratchpad/lib3")
import numpy as np,torch,torch.nn.functional as F,time,pickle,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import cat; from juge import charge,juge; from analyse2 import couche
from recal import corr,COL
H=Path(__file__).resolve().parent
def img(f,cx,cy,z,n=256):
    I=f['I'][::z,::z]; w,h,x,y,_=f['geometry']; o=np.zeros((n,n),np.uint8); X,Y=(-2*x-cx)//z+n//2,(-2*y-cy)//z+n//2; a,b=max(0,Y),max(0,X); c,d=min(n,Y+I.shape[0]),min(n,X+I.shape[1]); o[a:c,b:d]=I[a-Y:c-Y,b-X:d-X]; return np.concatenate([COL[o]*(o>=2)[...,None],(o>=2)[...,None]*1.5],2).astype(np.float32)
def prep(x):
    reg,J=x; r=cat.load(reg); out=[]
    for a,b in sorted(J):
        e=[]
        for k in(a,b):
            f=r['frames'][k]; y,x=np.nonzero(f['I']>=2); _,_,cx,cy,_=f['geometry']; e.append((x.min()-2*cx,x.max()-2*cx,y.min()-2*cy,y.max()-2*cy))
        e=np.array(e); ox=int(e[:,0].min()+e[:,1].max())//2; oy=int(e[:,2].min()+e[:,3].max())//2; z=int(max(1,np.ceil(max(np.hypot(p[1]-p[0],p[3]-p[2]) for p in e)/190),np.ceil(max(e[:,1].max()-e[:,0].min(),e[:,3].max()-e[:,2].min())/250))); out.append((a,b,ox,oy,z,img(r['frames'][a],ox,oy,z),img(r['frames'][b],ox,oy,z)))
    return reg,out
def cibles():
    P={}
    for o,nf,L in charge():
        t=o['types'][0]; ref=o['resref']
        if not(ref[:4]=='MDSW' or t in('monster','monster_icewind') and couche(t,ref)=='arme'): continue
        for x in L:
            if juge(x): P.setdefault(o['reg'],set()).add((x[3],x[4]))
    return P
if __name__=='__main__':
    t=time.time(); P=list(cibles().items()); print(len(P),'feuilles',sum(len(v) for _,v in P),'paires',round(time.time()-t),'s',flush=True); G=torch.arange(-177,181,6.).cuda(); R={}
    with ThreadPoolExecutor(6) as e:
        for reg,J in e.map(prep,P):
            R[reg]={}
            for i in range(0,len(J),24):
                q=J[i:i+24]; A,B=(torch.from_numpy(np.stack([x[j] for x in q])).cuda().permute(0,3,1,2) for j in(5,6)); a,b=F.avg_pool2d(A,2),F.avg_pool2d(B,2)
                d,_,_=corr(a,b,G[None].expand(len(q),-1)); d,_,_=corr(a,b,d[:,None]+torch.arange(-5,6,2.).cuda()[None]); d,dx,dy=corr(A,B,d[:,None]+torch.arange(-1.5,1.6,.5).cuda()[None])
                for x,u,v,w in zip(q,d.tolist(),dx.tolist(),dy.tolist()): R[reg][x[0],x[1]]=(np.radians(u),v*x[4],w*x[4],x[2],x[3])
    pickle.dump(R,open(H/'recal-m.pkl','wb')); print('fini',round(time.time()-t),'s')
