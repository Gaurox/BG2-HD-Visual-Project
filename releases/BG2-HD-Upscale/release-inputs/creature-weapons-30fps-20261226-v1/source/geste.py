"""Milieu d'une arme quelconque a partir de la table de gestes. Aucun reglage ni apprentissage par arme."""
import numpy as np,pickle,functools
from pathlib import Path
from scipy import ndimage
import rot
B=Path(__file__).parent/'gestes'; wrap=rot.wrap; C=rot.C
TWO={'GS','HB','S2','SP','QS','Q2','Q3','Q4'}
@functools.lru_cache(8)
def table(size,w,act): return pickle.load(open(B/f"{size}{2 if w in TWO else 1}{act}.pkl",'rb'))
def ends(f,t):
    """bouts de CETTE arme le long de l'axe commun"""
    I=f['I']; w,h,cx,cy,_=f['geometry']; y,x=np.nonzero(I>=2)
    if len(x)<=8 or t is None: return None
    p=np.stack([x-2*cx+.5,y-2*cy+.5],1); a=np.radians(t['th']); d=np.array([np.cos(a),np.sin(a)]); u=p@d; e=lambda q:p[np.abs(u-q)<=3].mean(0); c=p.mean(0)
    if t['fr']>.35:   # l'arme peut avoir une tete large : axe commun passant par son centre de poignee
        P=e(u.min()); return dict(P=P,Q=P+d*(u.max()-u.min()),n=len(p),th=t['th'])
    P=e(u.min()); return dict(P=P,Q=P+d*max(4,u.max()-u.min()),n=len(p),th=t['th'])
def elan(T,ia,ib,ip,iq,j):
    e=0
    for u,v in((ip,ia),(ib,iq)):
        if u is not None and v is not None and 0<=u<len(T) and 0<=v<len(T) and T[u] and T[v]:
            k=wrap(T[v]['th']-T[u]['th']); e+=k if abs(k)<=90 else 0
    return j-360*np.sign(j) if e*j<0 and abs(e)>=15 else j
def mid(fr,T,cy,ia,ib,ip,iq,t=.5):
    z={i:(ends(fr[cy[i]],T[i]) if i is not None and 0<=i<len(cy) else None) for i in(ip,ia,ib,iq)}; p,a,e,q=(z.get(i) for i in(ip,ia,ib,iq))
    if a is None or e is None: return None
    A=a['th']; j=wrap(e['th']-A); L=lambda v:np.hypot(*(v['Q']-v['P'])); kind='courbe'
    if abs(j)>60 and min(L(a),L(e))<30: return a,e,a['P']+(e['P']-a['P'])*t,a['Q']+(e['Q']-a['Q'])*t,'raccourci',j
    if abs(j)>120: j=elan(T,ia,ib,ip,iq,j); kind='frappe'
    D=A+j; pre=A+wrap(p['th']-A) if p else 1e9; post=D+wrap(q['th']-D) if q else 1e9; bad=kind=='frappe' or abs(pre-A)>70 or abs(post-D)>70
    f=lambda u,v,w,x:v+(w-v)*t+(0 if bad else 4*t*(1-t)*(v+w-u-x)/8)
    th=np.radians(f(pre,A,D,post)); P=f(p['P'] if p else 0,a['P'],e['P'],q['P'] if q else 0); l=max(6,f(L(p) if p else 0,L(a),L(e),L(q) if q else 0)); return a,e,P,P+l*np.array([np.cos(th),np.sin(th)]),kind,j
def warp(f,q,P,Q):
    """rotation + allongement, calcule seulement autour de l'arme ; rend I,F et coin (x0,y0) en repere x2 centre"""
    I=np.pad(f['I'],6); F=np.pad(f['F'],6); w,h,cx,cy,_=f['geometry']; ox,oy=-2*cx-6,-2*cy-6; H,W=I.shape
    u=q['Q']-q['P']; v=Q-P; lu,lv=max(4,np.hypot(*u)),max(4,np.hypot(*v)); u=u/lu; v=v/np.hypot(*v) if np.hypot(*v)>1 else u
    X=np.array([0,W,0,W])+ox-q['P'][0]; Y=np.array([0,0,H,H])+oy-q['P'][1]; a=(X*u[0]+Y*u[1])*lv/lu; b=-X*u[1]+Y*u[0]; px=P[0]+a*v[0]-b*v[1]; py=P[1]+a*v[1]+b*v[0]
    x0,y0=int(np.floor(px.min())),int(np.floor(py.min())); x1,y1=int(np.ceil(px.max())),int(np.ceil(py.max())); yy,xx=np.mgrid[y0:y1,x0:x1]; X=xx+.5-P[0]; Y=yy+.5-P[1]; a=(X*v[0]+Y*v[1])*lu/lv; b=-X*v[1]+Y*v[0]
    sx=q['P'][0]+a*u[0]-b*u[1]-ox-.5; sy=q['P'][1]+a*u[1]+b*u[0]-oy-.5; m=I>=2
    di,ni=ndimage.distance_transform_edt(~m,return_indices=True); sd=di-ndimage.distance_transform_edt(m); sd=sd+np.where(m,.5,-.5)
    body=ndimage.map_coordinates(sd,[sy,sx],order=1,mode='constant',cval=9)<.15
    ry=np.clip(np.rint(sy).astype(int),0,H-1); rx=np.clip(np.rint(sx).astype(int),0,W-1); gy,gx=ni[0][ry,rx],ni[1][ry,rx]
    return np.where(body,I[gy,gx],0).astype(np.uint8),np.where(body,F[gy,gx],0).astype(np.uint8),(x0,y0)
def draw(fr,T,cy,ia,ib,ip,iq,t=.5):
    o=mid(fr,T,cy,ia,ib,ip,iq,t)
    if o is None: return None
    a,e,P,Q,kind,j=o; f=a['n']>=e['n']; return (*warp(fr[cy[ia if f else ib]],a if f else e,P,Q),kind,j,P,Q)
def canvas(I,o,n=512):
    M=np.zeros((n,n),I.dtype); x,y=o[0]+n//2,o[1]+n//2; h,w=I.shape; a,b=max(0,y),max(0,x); c,d=min(n,y+h),min(n,x+w)
    if c>a and d>b: M[a:c,b:d]=I[a-y:c-y,b-x:d-x]
    return M
