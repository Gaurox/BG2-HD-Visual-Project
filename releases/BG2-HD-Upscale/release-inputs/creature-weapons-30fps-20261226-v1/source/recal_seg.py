"""Milieu des arcs, arbaletes et frondes a partir du recalage (recal.py), sans GPU"""
import pickle,numpy as np
from pathlib import Path
import geste
H=Path(__file__).resolve().parent/'recal'; load=lambda ref:pickle.load(open(H/f'{ref}.pkl','rb'))
def seg(par,t):
    th,dx,dy,ox,oy=par; R=lambda h:np.array([[np.cos(h),-np.sin(h)],[np.sin(h),np.cos(h)]]); d=np.array([dx,dy],float); o=np.array([ox,oy],float)
    if abs(th)<.05: g=lambda x:R(t*th)@x+t*d
    else: p=np.linalg.solve(np.eye(2)-R(th),d); g=lambda x:R(t*th)@(x-p)+p
    S=[np.zeros(2),np.array([40.,0])]; return [s+o for s in S],[g(s)+o for s in S],[g(R(-th)@(s-d))+o for s in S]
def draw(fr,R,k,l,t):
    if (k,l) not in R: return None
    S,A,B=seg(R[k,l],t); a,b=((fr[q]['I']>=2).sum() for q in(k,l)); f=a>=b if abs(a-b)>.15*max(a,b) else t<=.5
    return geste.warp(fr[k if f else l],dict(P=S[0],Q=S[1]),*(A if f else B))
