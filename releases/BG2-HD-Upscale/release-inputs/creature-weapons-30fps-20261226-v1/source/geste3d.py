"""Milieu par le geste 3D commun : direction interpolee dans l'espace puis projetee ; pivot = point de prise, deduit du mouvement. Aucun reglage par arme."""
import numpy as np,functools
import geste as G,lame3d
wrap=G.wrap; EL=40; MV=lame3d.proj(1,np.radians(EL)); canvas=G.canvas; TWO=G.TWO; table=G.table
def cub(u,v,w,x,t=.5):
    return v*(1-t)+w*t+(4*t*(1-t)*(v+w-u-x)/8 if u is not None and x is not None else 0)
@functools.lru_cache(16)
def dirs1(size,w,act):
    """[groupe de 9 vues][slot] -> direction 3D unitaire"""
    T=table(size,w,act); out=[]
    for g in range(len(T)//9):
        S=T[9*g:9*g+9]; n=max(map(len,S)); D=[]
        for s in range(n):
            b=lame3d.fit(S,s,MV); D.append(None if b is None else (b[1]/max(np.linalg.norm(b[1]),1e-6),float(np.median(b[2])),b[3],b[4]))
        # signe global continu dans le temps
        out.append([None if d is None else d[0] for d in D])
    return out
def dirs(size,w,act):
    import pickle
    return pickle.load(open(G.B/f"{size}{2 if w in TWO else 1}{act}.d3",'rb'))
def dirs_calc(size,w,act):
    """meme geste pour les 4 tailles : la taille demandee, corrigee par le consensus quand elle s'en ecarte de plus de 25 deg"""
    A={z:dirs1(z,w,act) for z in 'SMNL'}; out=[]
    for g,own in enumerate(A[size]):
        R=[]
        for s,d in enumerate(own):
            v=[A[z][g][s] for z in 'SMNL' if g<len(A[z]) and s<len(A[z][g]) and A[z][g][s] is not None]
            if len(v)>=3:
                m=max(v,key=lambda a:sum(min(float(a@b),.98) for b in v)); near=[b for b in v if a_(m,b)<25]
                if len(near)>=2 and (d is None or a_(m,d)>60): d=sum(near); d=d/np.linalg.norm(d)
            R.append(d)
        out.append(R)
    return out
a_=lambda a,b:float(np.degrees(np.arccos(np.clip(a@b,-1,1))))
def mid3(D,ia,ib,ip,iq,t):
    g=lambda i:D[i] if i is not None and 0<=i<len(D) else None
    a,b,p,q=g(ia),g(ib),g(ip),g(iq)
    if a is None or b is None: return None,0
    k=float(np.degrees(np.arccos(np.clip(a@b,-1,1))))
    if t!=.5 or k<100:
        o=np.radians(k); m=(a*np.sin((1-t)*o)+b*np.sin(t*o))/np.sin(o) if k>.5 else a
        if p is not None and q is not None and k<100 and a@p>.35 and b@q>.35: m=m/np.linalg.norm(m)+4*t*(1-t)*(a+b-p-q)/8*min(1,(100-k)/40)
    else: m=(a+b)/2+(a+b-(p if p is not None else a)-(q if q is not None else b))/8
    return m/max(np.linalg.norm(m),1e-6),k
def ends(f,d3,v):
    """bouts de cette arme le long de l'axe projete ; l'axe vu dans l'image prime s'il est net"""
    u=MV[v%9]@d3; n=np.hypot(*u); th=np.degrees(np.arctan2(u[1],u[0])); I=f['I']; w,h,cx,cy,_=f['geometry']; y,x=np.nonzero(I>=2)
    if len(x)<=8: return None
    p=np.stack([x-2*cx+.5,y-2*cy+.5],1); c=p.mean(0); U,s,V=np.linalg.svd(p-c,full_matrices=False)
    a=np.radians(th); d=np.array([np.cos(a),np.sin(a)]); q=p@d; e=lambda z:p[np.abs(q-z)<=3].mean(0); P=e(q.min()); Q=P+d*max(4,q.max()-q.min()); return dict(P=P,Q=Q,n=len(p),th=th,pr=max(n,.12),el=1-s[1]/max(s[0],1e-6))
@functools.lru_cache(64)
def _x(k): return None
def prise(fr,D,cyc,cs):
    """fraction rho le long de l'arme qui bouge le moins quand elle tourne"""
    num=den=0.
    for c in cs:
        g=D[c//9]; z=None; last=None
        for s,k in enumerate(cyc[c]):
            e=ends(fr[k],g[s],c) if s<len(g) and g[s] is not None else None
            if last and e and abs(wrap(e['th']-last['th']))>15:
                dp=e['P']-last['P']; dv=(e['Q']-e['P'])-(last['Q']-last['P']); num-=dp@dv; den+=dv@dv
            last=e
    return float(np.clip(num/den,0,.8)) if den else .1
def mid(fr,D,cy,c,rho,ia,ib,ip,iq,t=.5):
    g=D[c//9]; z={i:(ends(fr[cy[i]],g[i],c) if i is not None and 0<=i<len(cy) and i<len(g) and g[i] is not None else None) for i in(ip,ia,ib,iq)}; p,a,e,q=(z.get(i) for i in(ip,ia,ib,iq))
    if a is None or e is None: return None
    m,k=mid3(g,ia,ib,ip,iq,t); u=MV[c%9]@m; n=np.hypot(*u); u=u/max(n,1e-6); X=lambda v:None if v is None else v['P']+rho*(v['Q']-v['P']); L=lambda v:np.hypot(*(v['Q']-v['P']))
    near=lambda v,r:v if v is not None and r is not None and np.hypot(*(X(v)-X(r)))<40 else None
    pp,qq=near(p,a),near(e,None) if False else near(q,e); x=cub(X(pp),X(a),X(e),X(qq),t); wa,we=a['pr']**2,e['pr']**2; L3=(L(a)/a['pr']*wa+L(e)/e['pr']*we)/(wa+we); l=max(6,L3*n); P=x-rho*l*u
    return a,e,P,P+l*u,k
def draw(fr,D,cy,c,rho,ia,ib,ip,iq,t=.5,T=None):
    if T is not None and T[ia] and T[ib] and abs(wrap(T[ib]['th']-T[ia]['th']))<(15 if ib-ia==1 else 30):   # petit mouvement : rotation dans l'image
        o=G.draw(fr,T,cy,ia,ib,ip,iq,t)
        if o is not None: return (*o[:3],0,o[5],o[6])
    o=mid(fr,D,cy,c,rho,ia,ib,ip,iq,t)
    if o is None: return None
    a,e,P,Q,k=o; f=a['pr']*a['n']**.5>=e['pr']*e['n']**.5; return (*G.warp(fr[cy[ia if f else ib]],a if f else e,P,Q),k,P,Q)
