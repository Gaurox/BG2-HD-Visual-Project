"""Pose rigide : poignee P + pointe Q par image, milieu par rotation, warp inverse de la vraie lame."""
import lames,numpy as np
from scipy import ndimage
C=256; D=512          # canevas x2, centre BAM en (C,C)
def place(f):
    I=np.zeros((D,D),np.uint8); F=np.zeros((D,D),np.uint8); w,h,cx,cy,_=f['geometry']; H,W=f['I'].shape
    y,x=C-2*cy,C-2*cx; I[y:y+H,x:x+W]=f['I']; F[y:y+H,x:x+W]=f['F']; return I,F
def rect(f):
    w,h,cx,cy,_=f['geometry']; return C-2*cx,C-2*cy,C-2*cx+2*w,C-2*cy+2*h
def pose(f):
    I=f['I']; w,h,cx,cy,_=f['geometry']; m=I>=2
    if m.sum()<=8: return None
    y,x=np.nonzero(m); p=np.stack([x-2*cx+.5,y-2*cy+.5],1); v=I[m]; hilt=(v<16)|(v>=100)
    c=p.mean(0); d=np.linalg.svd(p-c,full_matrices=False)[2][0]; t=(p-c)@d; sure=min(hilt.sum(),(~hilt).sum())
    if sure and np.median(t[hilt])>np.median(t[~hilt]): d=-d; t=-t
    e=lambda q:p[np.abs(t-q)<=3].mean(0)
    return dict(P=e(t.min()),Q=e(t.max()),n=len(p),sure=int(sure))
def poses(r,c):
    z=[pose(r['frames'][k]) for k in r['cycles'][c]]
    # sens poignee->pointe : chemin de moindre rotation sur la sequence, inverser coute 50 deg par pixel de poignee vu
    seg=[]; cur=[]
    for s,q in enumerate(z):
        if q is None: seg.append(cur); cur=[]
        else: cur.append(s)
    seg.append(cur)
    for g in seg:
        if not g: continue
        A=[ang(z[s]) for s in g]; pen=[50*z[s]['sure'] for s in g]; best=[[0,pen[0]]]; back=[]
        for n in range(1,len(g)):
            row=[]; bk=[]
            for f in(0,1):
                c=[best[-1][e]+abs(wrap(A[n]+180*f-A[n-1]-180*e)) for e in(0,1)]; e=int(c[1]<c[0]); row.append(c[e]+pen[n]*f); bk.append(e)
            best.append(row); back.append(bk)
        f=int(best[-1][1]<best[-1][0])
        for n in range(len(g)-1,-1,-1):
            if f: q=z[g[n]]; q['P'],q['Q']=q['Q'],q['P']
            if n: f=back[n-1][f]
    return z
ang=lambda q:np.degrees(np.arctan2(*(q['Q']-q['P'])[::-1])); wrap=lambda a:(a+180)%360-180
def jumps(z): return [None if a is None or b is None else wrap(ang(b)-ang(a)) for a,b in zip(z,z[1:])]
def midpose(z,J,s):
    a,b=z[s],z[s+1]; j=J[s]
    if abs(j)>120 and s!=6 and min(a['sure'],b['sure'])<=5:   # hors frappe (slot 6), poignee presque cachee : sens de l'autre pose
        if a['sure']<b['sure']: a=dict(a,P=a['Q'],Q=a['P'])
        else: b=dict(b,P=b['Q'],Q=b['P'])
        j=wrap(ang(b)-ang(a))
    la,lb=(np.hypot(*(q['Q']-q['P'])) for q in(a,b)); P=(a['P']+b['P'])/2
    if abs(j)>60 and max(min(la,lb),0)<30: # lame vers/depuis l'observateur : passage par le raccourci
        return P,(a['Q']+b['Q'])/2,'raccourci',a,b
    if abs(j)>120:                        # frappe : sens donne par l'elan
        e=sum(J[k] for k in(s-1,s+1) if 0<=k<len(J) and J[k] is not None and abs(J[k])<=90)
        if e*j<0 and abs(e)>=15: j-=360*np.sign(j)
    t=np.radians(ang(a)+j/2); L=(la+lb)/2
    return P,P+L*np.array([np.cos(t),np.sin(t)]),'frappe' if abs(j)>120 else 'rotation',a,b
def warp(f,q,P,Q):
    I,F=place(f); u=q['Q']-q['P']; v=Q-P; lu,lv=np.hypot(*u),max(4,np.hypot(*v)); u/=lu; v=v/np.hypot(*v) if np.hypot(*v)>1 else u
    yy,xx=np.mgrid[0:D,0:D]; X=xx+.5-C-P[0]; Y=yy+.5-C-P[1]
    a=(X*v[0]+Y*v[1])*lu/lv; b=-X*v[1]+Y*v[0]
    sx=q['P'][0]+a*u[0]-b*u[1]+C-.5; sy=q['P'][1]+a*u[1]+b*u[0]+C-.5
    m=I>=2; sd=ndimage.distance_transform_edt(~m)-ndimage.distance_transform_edt(m); sd=sd+np.where(m,.5,-.5)
    body=ndimage.map_coordinates(sd,[sy,sx],order=1,mode='nearest')<0.15
    ni=ndimage.distance_transform_edt(~m,return_distances=False,return_indices=True)
    ry=np.clip(np.rint(sy).astype(int),0,D-1); rx=np.clip(np.rint(sx).astype(int),0,D-1); gy,gx=ni[0][ry,rx],ni[1][ry,rx]
    return np.where(body,I[gy,gx],0).astype(np.uint8),np.where(body,F[gy,gx],0).astype(np.uint8)
def compute(r,c):
    z=poses(r,c); J=jumps(z); cy=r['cycles'][c]; out=[]
    for s in range(len(cy)-1):
        if z[s] is None or z[s+1] is None: out.append((s,None,None,None,'vide')); continue
        P,Q,kind,a,b=midpose(z,J,s); left=a['n']>=b['n']; k=s if left else s+1
        I,F=warp(r['frames'][cy[k]],a if left else b,P,Q); out.append((s,I,F,(z[s],z[s+1],P,Q,J[s]),kind))
    return out
def crop(I,f): x0,y0,x1,y1=rect(f); o=np.zeros_like(I); o[y0:y1,x0:x1]=I[y0:y1,x0:x1]; return o
