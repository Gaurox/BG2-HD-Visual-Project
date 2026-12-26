"""Arcs, arbalete, fronde : recalage rigide gauche->droite par correlation, sans table. Sortie recal/<ref>.pkl {(k,l):(angle rad,dx,dy)} en repere x2 centre"""
import sys; sys.path.append("C:/Users/Adrien/AppData/Local/Temp/claude/s/369348734081/scratchpad/lib3")
import numpy as np,torch,torch.nn.functional as F,time,json,sqlite3,pickle
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import lames,natif
H=Path(__file__).resolve().parent; ptr=json.loads(Path("sprite/index/palette-work-plan.json").read_bytes())
with sqlite3.connect(Path(ptr["path"]).resolve().as_uri()+"?mode=ro&immutable=1",uri=True) as db: rgb=np.frombuffer(db.execute("SELECT rgb_u8_256x3 FROM profile_palettes WHERE name='REF'").fetchone()[0],np.uint8).reshape(256,3)
c=rgb/255.; COL=(.65+.35*c/np.maximum(c.max(1,keepdims=True),1e-3)).astype(np.float32)-.5; COL[:2]=0
def img(f,cx,cy,n=256):
    """4 canaux, carre n en pixels x2 centre sur (cx,cy)"""
    I=f['I']; w,h,x,y,_=f['geometry']; o=np.zeros((n,n),np.uint8); X,Y=-2*x-cx+n//2,-2*y-cy+n//2; a,b=max(0,Y),max(0,X); c,d=min(n,Y+I.shape[0]),min(n,X+I.shape[1]); o[a:c,b:d]=I[a-Y:c-Y,b-X:d-X]
    return np.concatenate([COL[o]*(o>=2)[...,None],(o>=2)[...,None]*1.5],2).astype(np.float32)
def corr(A,B,deg):
    """A,B: P,4,n,n ; deg: P,D -> meilleur (deg,dx,dy) par paire"""
    P,_,n,_=A.shape; D=deg.shape[1]; a=torch.deg2rad(deg).reshape(-1); c,s,z=torch.cos(a),torch.sin(a),torch.zeros_like(a); th=torch.stack([torch.stack([c,s,z],1),torch.stack([-s,c,z],1)],1); R=F.grid_sample(A[:,None].expand(P,D,4,n,n).reshape(-1,4,n,n),F.affine_grid(th,(P*D,4,n,n),align_corners=False),align_corners=False)
    q=(torch.fft.rfft2(B)[:,None]*torch.fft.rfft2(R).conj().reshape(P,D,4,n,n//2+1)).sum(2); q=torch.fft.irfft2(q,s=(n,n)).flatten(2); v,i=q.max(2); v=v-.0004*v.amax(1,keepdim=True)*deg.abs(); k=v.argmax(1); r=torch.arange(P,device=v.device); i=i[r,k]; dy,dx=i//n,i%n; f=lambda t:t-n*(t>n//2-1); return deg[r,k],f(dx),f(dy)
def pairs(ref):
    r=lames.load(ref); nat,_,loop=natif.cycles(ref,r); J=set()
    for c,cy in enumerate(nat):
        for a,b in list(zip(cy,cy[1:]))+([(cy[-1],cy[0])] if c in loop else []):
            if a!=b and min((r['frames'][k]['I']>=2).sum() for k in(a,b))>12: J.add((a,b))
    out=[]
    for a,b in sorted(J):
        e=[]
        for k in(a,b):
            f=r['frames'][k]; y,x=np.nonzero(f['I']>=2); w,h,cx,cy,_=f['geometry']; e.append((x.min()-2*cx,x.max()-2*cx,y.min()-2*cy,y.max()-2*cy))
        e=np.array(e); ox=int(min(e[:,0].min(),1e9)+e[:,1].max())//2; oy=int(e[:,2].min()+e[:,3].max())//2; out.append((a,b,ox,oy,img(r['frames'][a],ox,oy),img(r['frames'][b],ox,oy)))
    return ref,out
def main(refs):
    t=time.time(); n=0; G=torch.arange(-177,181,6.).cuda()
    for lot in range(0,len(refs),4):
        with ThreadPoolExecutor(4) as e: L=list(e.map(pairs,refs[lot:lot+4]))
        for ref,J in L:
            res={}
            for i in range(0,len(J),24):
                q=J[i:i+24]; A,B=(torch.from_numpy(np.stack([x[j] for x in q])).cuda().permute(0,3,1,2) for j in(4,5)); a,b=F.avg_pool2d(A,2),F.avg_pool2d(B,2)
                d,_,_=corr(a,b,G[None].expand(len(q),-1)); d,_,_=corr(a,b,d[:,None]+torch.arange(-5,6,2.).cuda()[None]); d,dx,dy=corr(A,B,d[:,None]+torch.arange(-1.5,1.6,.5).cuda()[None])
                for x,u,v,w in zip(q,d.tolist(),dx.tolist(),dy.tolist()): res[x[0],x[1]]=(np.radians(u),v,w,x[2],x[3])
            pickle.dump(res,open(H/'recal'/f'{ref}.pkl','wb')); n+=len(res)
    print(len(refs),'feuilles',n,'paires',round(time.time()-t),'s')
def seg(par,t):
    """demi-mouvement : segments (P,Q) source gauche -> milieu et droite -> milieu"""
    th,dx,dy,ox,oy=par; R=lambda h:np.array([[np.cos(h),-np.sin(h)],[np.sin(h),np.cos(h)]]); d=np.array([dx,dy],float); o=np.array([ox,oy],float)
    if abs(th)<.05: g=lambda x:R(t*th)@x+t*d
    else: p=np.linalg.solve(np.eye(2)-R(th),d); g=lambda x:R(t*th)@(x-p)+p
    S=[np.zeros(2),np.array([40.,0])]; ga=[g(s)+o for s in S]; gb=[g(R(-th)@(s-d))+o for s in S]; return [s+o for s in S],ga,gb
if __name__=='__main__':
    A=[f'WQ{z}{w}{a}' for z in 'SMNL' for w,v in(('BS',('SA','G1')),('BW',('SA','G1')),('CB',('SX','G1')),('SL',('SS','G1'))) for a in v]; main(sys.argv[1:] or A)
