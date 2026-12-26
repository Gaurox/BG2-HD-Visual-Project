"""Lecture/ecriture d'une feuille : listes affichees et tables modifiables, images nouvelles (cadre natif elargi, feuille + BAM), images devenues inutiles retirees."""
import json,struct,zlib,hashlib,tempfile
from pathlib import Path
import numpy as np
import natif,lames,palette_registry as v6,palette_compact_registry as compact,creature_interp_30fps as rec,palette_frac_encode as char
H=Path(__file__).resolve().parent; NONE=65535
def lire(p):
    raw=Path(p).read_bytes()
    with tempfile.TemporaryDirectory() as t: l=Path(t)/'x'; l.write_bytes(compact.expand(raw)); return raw,lames.registry.inspect(l,include_frames=True)['resources'][0]
def allege(raw,show,tw):
    """retrait seul : aucun plan reecrit"""
    meta,planes=compact.expand_metadata(raw); PB=compact.PROFILE_BYTES; n,nc2=struct.unpack_from('<II',meta,72); Z=v6.FRAME.size; p0=80+PB; desc=[meta[p0+k*Z:p0+k*Z+Z] for k in range(n)]; pos=p0+n*Z; vu=set(); nc=len(show)
    for i in range(nc2):
        k,=struct.unpack_from('<I',meta,pos)
        if i<2*nc: vu|=set(struct.unpack_from(f'<{k}I',meta,pos+4))   # la derniere liste est le marqueur, pas des images
        pos+=4+4*k
    assert pos==len(meta); reste={k for x in(*show,*tw) for k in x}; keep=[k for k in range(n) if k in reste or k not in vu]; M={k:i for i,k in enumerate(keep)}; M[NONE]=NONE; off=0; pl=[]
    for d in desc: f=v6.FRAME.unpack(d); k=f[8]+f[266]; pl.append(planes[off:off+k]); off+=k
    assert off==len(planes); show=[[M[k] for k in x] for x in show]; tw=[[M[k] for k in x] for x in tw]
    out=meta[:72]+struct.pack('<II',len(keep),nc2)+meta[80:p0]+b''.join(desc[k] for k in keep)+b''.join(struct.pack(f'<I{len(x)}I',len(x),*x) for x in[*show,*tw,[NONE,0xf30f,nc]])
    return fin(out,b''.join(pl[k] for k in keep),show,tw,len(keep),sum(4*v6.FRAME.unpack(desc[k])[0]*v6.FRAME.unpack(desc[k])[1] for k in keep))
def fin(out,pl,show,tw,n,ib):
    z=zlib.compress(bytes(out),9); blob=struct.pack('<8s4I',compact.MAGIC,10,2,len(z),len(out))+z+pl; sha,crc,size=rec.file_info(blob); fn=rec.registry.catalog_shard_filename(sha); (H/'shards'/fn).write_bytes(blob)
    return dict(sha256=sha,crc32=crc,bytes=size,registry=fn,frames=n,index_bytes=ib),[(c,s,k,tw[c][s] if tw[c][s]!=NONE else -1) for c,x in enumerate(show) for s,k in enumerate(x) if k!=NONE]
def pad(I,g,G):
    w,h,x,y=g[:4]; W,Q,X,Y=G; o=np.zeros((2*Q,2*W),np.uint8); o[2*(Y-y):2*(Y-y)+2*h,2*(X-x):2*(X-x)+2*w]=I; return o
def unis(nat,listes,nf,need):
    """image creee partagee par deux poses natives de meme cadre : elargissement commun"""
    P={}; own={}
    def r(k):
        while P.get(k,k)!=k: k=P[k]
        return k
    for c,L in listes:
        for s,k in enumerate(L):
            if k!=65535 and k>=nf:
                a=own.setdefault(k,nat[c][s]); x,y=r(a),r(nat[c][s])
                if x!=y: P[x]=y
    G={}
    for k in need: u=G.get(r(k)); v=need[k]; G[r(k)]=v if u is None else (min(u[0],v[0]),min(u[1],v[1]),max(u[2],v[2]),max(u[3],v[3]))
    for k in {v for c,L in listes for v in nat[c]}:
        if r(k) in G: need[k]=G[r(k)]
    return own
def refait(ref,raw,q,bam0,nat,show,tw,new,ombre=True,besoin=None):
    """show/tw : indices ou -1-i (image nouvelle i) ; new : [(k natif du slot,x0,y0,I,F)] en x2 relatif au centre"""
    meta,_=compact.expand_metadata(raw); PB=compact.PROFILE_BYTES; frames,cyc,lookup,pal,tr=bam0; nf=len(frames); nc=len(show); need={}
    for k,x,y,a,b in new: bx=(x//2,y//2,-(-(x+a.shape[1])//2),-(-(y+a.shape[0])//2)); u=need.get(k,bx); need[k]=(min(u[0],bx[0]),min(u[1],bx[1]),max(u[2],bx[2]),max(u[3],bx[3]))
    for k,u in(besoin or {}).items(): v=need.get(k,u); need[k]=(min(u[0],v[0]),min(u[1],v[1]),max(u[2],v[2]),max(u[3],v[3]))
    own=unis(nat,[(c,L) for c in range(nc) for L in(show[c],tw[c])],nf,need)
    geo=[]; nd=[]
    for k,(w,h,x,y,a) in enumerate(frames):
        assert tuple(q['frames'][k]['geometry'][:4])==(w,h,x,y); L=(-x,-y,w-x,h-y); u=need.get(k,L); L=(min(L[0],u[0]),min(L[1],u[1]),max(L[2],u[2]),max(L[3],u[3])); g=(L[2]-L[0],L[3]-L[1],-L[0],-L[1]); p=np.full((g[1],g[0]),tr,np.uint8); p[g[3]-y:g[3]-y+h,g[2]-x:g[2]-x+w]=a; geo.append(g); nd.append((*g,p))
    bam=natif.encode(nd,cyc,lookup,pal,tr); chk,c2,l2,p2,_=natif.decode(bam); assert (c2,l2,p2)==(cyc,lookup,pal) and all(np.array_equal(a[4],b[4]) and a[:4]==b[:4] for a,b in zip(chk,nd)); (H/'bam'/f'{ref}.BAM').write_bytes(bam)
    vus={k for x in show for k in x if k!=NONE and (k<0 or k>=nf)}; keep=list(range(nf))   # la DLL veut les images de la liste affichee juste apres les natives
    suite=keep+sorted((k for k in vus if k>=0))+sorted((k for k in vus if k<0),reverse=True); reste=sorted(k for k in own if k not in vus)+[-1-i for i in range(len(new)) if -1-i not in vus]; suite+=reste; M={k:i for i,k in enumerate(suite)}; M[NONE]=NONE; d2=bytearray(); pl=bytearray(); ib=0
    def add(g,t,I,F,dep,reps):
        nonlocal ib
        fl=int(bool(F.any())); e=[]; cd=[]
        for plain in(I.tobytes(),F.tobytes() if fl else b''): z=zlib.compress(plain,9) if plain else b''; u=len(z)<len(plain); e.append(z if u else plain); cd.append(2 if u else 0)
        d2.extend(v6.FRAME.pack(*g,t,cd[0],fl,0,len(e[0]),*[int(v) for v in reps],bytes(dep),len(e[1]),cd[1])); pl.extend(e[0]+e[1]); ib+=4*g[0]*g[1]
    def vieille(k):
        f=q['frames'][k]; g=f['geometry']; G=geo[k if k<nf else own[k]]; assert k<nf or tuple(g[:4])==frames[own[k]][:4]; I,F=pad(f['I'],g,G),pad(f['F'],g,G); dep=bytearray(f['dep'] if isinstance(f['dep'],bytes) else np.asarray(f['dep'],np.uint8).tobytes()); dep[0]|=int((I==0).any())
        if k>=nf: reps=rec.representatives(I,G[0],G[1])
        else:
            w,h,x,y=g[:4]; reps=np.array(f['representatives'],np.int64); ok=reps!=NONE; v=reps[ok]; reps[ok]=(v//w+G[3]-y)*G[0]+v%w+G[2]-x; px=nd[k][4].reshape(-1)
            if G!=tuple(g[:4]): reps[tr]=int(np.flatnonzero(px==tr)[0])
            assert all(px[v]==i for i,v in enumerate(reps) if v!=NONE)
        add(G,g[4],I,F,bytes(dep),reps)
    def neuve(k,x0,y0,a,b):
        G=geo[k]; I=pad(q['frames'][k]['I'],q['frames'][k]['geometry'],G); I=np.where(I==1,1,0).astype(np.uint8) if ombre else np.zeros_like(I); F=np.zeros_like(I); y,x=y0+2*G[3],x0+2*G[2]; S=np.s_[y:y+a.shape[0],x:x+a.shape[1]]; assert x>=0 and y>=0 and I[S].shape==a.shape; m=a>0; I[S]=np.where(m,a,I[S]); F[S]=np.where(m,b,0); dep=np.asarray(q['profile'].dependencies(I,F),np.uint8); add(G,q['frames'][k]['geometry'][4],I,F,dep.tobytes(),rec.representatives(I,G[0],G[1]))
    for k in suite: vieille(k) if k>=0 else neuve(*new[-1-k])
    show=[[M[k] for k in x] for x in show]; tw=[[M[k] for k in x] for x in tw]; n=len(suite)
    out=meta[:40]+hashlib.sha256(bam).digest()+struct.pack('<II',n,2*nc+1)+meta[80:80+PB]+bytes(d2)+b''.join(struct.pack(f'<I{len(x)}I',len(x),*x) for x in[*show,*tw,[NONE,0xf30f,nc]])
    o,ora=fin(out,bytes(pl),show,tw,n,ib); o.update(besoin=need,nouvelles=len(new),bam_sha256=hashlib.sha256(bam).hexdigest().upper(),bam_bytes=len(bam),cadre_max=[max(g[0] for g in geo),max(g[1] for g in geo)],avant_max=[max(f[0] for f in frames),max(f[1] for f in frames)]); return o,ora
