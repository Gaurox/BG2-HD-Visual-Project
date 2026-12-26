"""Direction 3D de l'arme par slot, commune aux 9 vues d'une animation. v_c = raccourci * (cos,sin) = projection de Rz(phi_c) d"""
import pickle,numpy as np
from pathlib import Path
H=Path(__file__).resolve().parent/'gestes'
def proj(sens,el):
    M=[]
    for c in range(9):
        p=np.radians(sens*22.5*c); R=np.array([[np.cos(p),-np.sin(p),0],[np.sin(p),np.cos(p),0],[0,0,1]]); M.append(np.array([[1,0,0],[0,np.sin(el),-np.cos(el)]])@R)
    return np.stack(M)
def fit(T,s,M):
    """moindres carres robustes, signe de chaque vue revisable"""
    I=[c for c in range(9) if s<len(T[c]) and T[c][s]]
    if len(I)<5: return None
    V=np.stack([min(1.1,T[c][s]['fr'])*np.array([np.cos(np.radians(T[c][s]['th'])),np.sin(np.radians(T[c][s]['th']))]) for c in I]); A=M[I]; best=None
    for start in range(len(I)+1):
        sg=np.ones(len(I)); W=np.ones(len(I))
        if start: # depart sur une paire de vues voisines
            W[:]=0; W[[start-1,(start+2)%len(I),(start+4)%len(I)]]=1
        for _ in range(12):
            d=np.linalg.lstsq((A*W[:,None,None]).reshape(-1,3),(V*(sg*W)[:,None]).reshape(-1),rcond=None)[0]; P=A@d; sg=np.where((P*V).sum(1)<0,-1.,1.); r=np.linalg.norm(P-V*sg[:,None],axis=1); W=1/np.maximum(r,.08)**.5
        cost=np.minimum(r,.5).mean()+.12*(sg<0).mean()*(1 if (sg<0).sum()<=len(I)/2 else 1)
        if best is None or cost<best[0]: best=(cost,d,r,sg,I)
    return best
if __name__=='__main__':
    for el in(35,41.8,48.6,55,60):
        for se in(1,-1):
            M=proj(se,np.radians(el)); R=[];N=[];S=[];n=0
            for p in sorted(H.glob('*.pkl')):
                if 'G1' in p.stem or p.stem[0] not in 'M': continue
                T=pickle.load(open(p,'rb'))
                for s in range(len(T[0])):
                    b=fit(T,s,M)
                    if b: R+=list(b[2]); N.append(np.linalg.norm(b[1])); S.append((b[3]<0).sum()); n+=1
            print(el,se,'poses',n,'residu median %.3f p90 %.3f'%(np.median(R),np.percentile(R,90)),'norme %.2f±%.2f'%(np.mean(N),np.std(N)),'vues au signe contraire %.1f%%'%(100*sum(S)/len(R)))
