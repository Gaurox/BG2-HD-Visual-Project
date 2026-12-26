"""Comme corps.py pour les personnages, casques, boucliers, mais cadres natifs elargis (feuille + BAM) : aucune image creee du releve n'est coupee."""
import json,struct,zlib,time,hashlib
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import corps as B, cat, natif, lames
from corps import R,H,NONE,v6,compact,rec,D
import palette_frac_encode as char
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
def write(ref,name,q,bam0,tab,new,need,nat):
    """new : [(k natif, x0, y0, I, F)] en coordonnees x2 relatives au centre ; tab : {c:[-1-i | NONE]}"""
    raw=(lames.G/name).read_bytes(); meta,_=compact.expand_metadata(raw); PB=compact.PROFILE_BYTES; frames,cyc,lookup,pal,tr=bam0; nf=len(frames); nc=q['cycles'][-1][2]; show=[list(c) for c in q['cycles'][:nc]]; tw=[list(c) for c in q['cycles'][nc:2*nc]]
    own=unis(nat,[(c,L) for c in range(nc) for L in([show[c]] if c in tab else [show[c],tw[c]])],nf,need)
    geo=[]; nd=[]
    for k,(w,h,x,y,a) in enumerate(frames):
        assert tuple(q['frames'][k]['geometry'][:4])==(w,h,x,y); L=(-x,-y,w-x,h-y); u=need.get(k,L); L=(min(L[0],u[0]),min(L[1],u[1]),max(L[2],u[2]),max(L[3],u[3])); g=(L[2]-L[0],L[3]-L[1],-L[0],-L[1]); p=np.full((g[1],g[0]),tr,np.uint8); p[g[3]-y:g[3]-y+h,g[2]-x:g[2]-x+w]=a; geo.append(g); nd.append((*g,p))
    bam=natif.encode(nd,cyc,lookup,pal,tr); chk,c2,l2,p2,_=natif.decode(bam); assert (c2,l2,p2)==(cyc,lookup,pal) and all(np.array_equal(a[4],b[4]) and a[:4]==b[:4] for a,b in zip(chk,nd)); (H/'bam'/f'{ref}.BAM').write_bytes(bam)
    for c in range(nc):
        if c in tab: tw[c]=tab[c]
    keep=list(range(nf))+sorted(own); M={k:i for i,k in enumerate(keep)}; M.update({-1-i:len(keep)+i for i in range(len(new))}); M[NONE]=NONE; assert all(k in M for x in show for k in x); d2=bytearray(); pl=bytearray(); ib=0
    def add(g,t,I,F,dep,reps):
        nonlocal ib
        fl=int(bool(F.any())); e=[]; cd=[]
        for plain in(I.tobytes(),F.tobytes() if fl else b''): z=zlib.compress(plain,9) if plain else b''; u=len(z)<len(plain); e.append(z if u else plain); cd.append(2 if u else 0)
        d2.extend(v6.FRAME.pack(*g,t,cd[0],fl,0,len(e[0]),*[int(v) for v in reps],bytes(dep),len(e[1]),cd[1])); pl.extend(e[0]+e[1]); ib+=4*g[0]*g[1]
    for k in keep:
        f=q['frames'][k]; g=f['geometry']; G=geo[k if k<nf else own[k]]; assert k<nf or tuple(g[:4])==frames[own[k]][:4]; I,F=pad(f['I'],g,G),pad(f['F'],g,G); dep=bytearray(f['dep'] if isinstance(f['dep'],bytes) else np.asarray(f['dep'],np.uint8).tobytes()); dep[0]|=int((I==0).any())
        if k>=nf: reps=rec.representatives(I,G[0],G[1])
        else:
            w,h,x,y=g[:4]; reps=np.array(f['representatives'],np.int64); ok=reps!=NONE; v=reps[ok]; reps[ok]=(v//w+G[3]-y)*G[0]+v%w+G[2]-x; px=nd[k][4].reshape(-1)
            if G!=tuple(g[:4]): reps[tr]=int(np.flatnonzero(px==tr)[0])
            assert all(px[v]==i for i,v in enumerate(reps) if v!=NONE)
        add(G,g[4],I,F,bytes(dep),reps)
    for k,x0,y0,a,b in new:
        G=geo[k]; I=np.zeros((2*G[1],2*G[0]),np.uint8); F=I.copy(); y,x=y0+2*G[3],x0+2*G[2]; assert x>=0 and y>=0 and y+a.shape[0]<=I.shape[0] and x+a.shape[1]<=I.shape[1]; I[y:y+a.shape[0],x:x+a.shape[1]]=a; F[y:y+a.shape[0],x:x+a.shape[1]]=b; dep=char.dependency_mask(I,F); char.check_contract(I,I,F,dep); add(G,q['frames'][k]['geometry'][4],I,F,dep.tobytes(),rec.representatives(I,G[0],G[1]))
    show=[[M[k] for k in x] for x in show]; tw=[[M[k] for k in x] for x in tw]; n=len(keep)+len(new)
    out=meta[:40]+hashlib.sha256(bam).digest()+struct.pack('<II',n,2*nc+1)+meta[80:80+PB]+bytes(d2)+b''.join(struct.pack(f'<I{len(x)}I',len(x),*x) for x in[*show,*tw,[NONE,0xf30f,nc]])
    z=zlib.compress(out,9); blob=struct.pack('<8s4I',compact.MAGIC,10,2,len(z),len(out))+z+bytes(pl); sha,crc,size=rec.file_info(blob); fn=rec.registry.catalog_shard_filename(sha); (H/'shards'/fn).write_bytes(blob)
    ora=''.join(f'@ {ref} {c} {s} {k} {tw[c][s] if tw[c][s]!=NONE else -1}\n' for c,x in enumerate(show) for s,k in enumerate(x))
    return dict(sha256=sha,crc32=crc,bytes=size,registry=fn,frames=n,index_bytes=ib,old=name,old_bytes=len(raw),nouvelles=len(new),bam_sha256=hashlib.sha256(bam).hexdigest().upper(),bam_bytes=len(bam),cadre_max=[max(g[0] for g in geo),max(g[1] for g in geo)],avant_max=[max(f[0] for f in frames),max(f[1] for f in frames)]),ora
if __name__=='__main__':
    t0=time.time(); rep={}; O={}; CORPS=[(a,r) for _,r,a in json.loads((H/'cibles.json').read_text())['corps'] if r[3:5] not in('H6','ZW')]; import sys; PA=int(sys.argv[1]); CORPS=CORPS[PA::3]
    import torch; P=B.mod('produce_6110',R/'pipeline/recipes/character-rife-6110-20261214-v1/produce.py'); _,_,fitting,colors,_=P.palette_data(); fit=P.Fit(fitting); lut=torch.from_numpy(colors).to(device='cuda',dtype=torch.float32).div_(255); E={}; pool=ThreadPoolExecutor(8); W=[]
    for i,(an,r) in enumerate(CORPS):
        if i%25==0: print(i,round(time.time()-t0),"s",flush=True)
        x=D[an][r]; q=cat.load(x[0],x[2]); bam0=natif.decode(natif.rawbam(r)); nat,_,_=natif.cycles(r,q,bam0); nc=len(nat); tw=q['cycles'][nc:2*nc]; J={}; tab={}
        for c in range(81,90):
            tab[c]=[NONE]*len(nat[c])
            for s in range(1,len(nat[c])):
                if s!=2 and tw[c][s-1]!=NONE: J.setdefault((nat[c][s],nat[c][s-1]),[]).append((c,s))
        T=[]
        for (k,l),cs in J.items():
            F=lambda i:(tuple(q['frames'][i]['geometry']),q['frames'][i]['I'],q['frames'][i]['F'],None,True); a5,b5=F(k),F(l); size,ox,oy,box=P.pair_geometry(a5[0],b5[0])
            if size==320: size,ox,oy=384,ox+32,oy+32; box=tuple(slice(v.start+32,v.stop+32) for v in box)
            if size not in E: E[size]=P.Motion(size,lut)
            a,b=P.make_canvas(a5,size,ox,oy),P.make_canvas(b5,size,ox,oy); sy,sx=box; mid=E[size].run(a,b,box); wh=((sx.stop-sx.start)//2,(sy.stop-sy.start)//2)
            T.append((k,cs,sx.start-ox,sy.start-oy,pool.submit(P.finish,fit,colors,((*wh,0,0,0),)+a5[1:],(a[0][sy,sx],a[1][sy,sx]),(b[0][sy,sx],b[1][sy,sx]),(slice(0,2*wh[1]),slice(0,2*wh[0])),mid)))
        new=[]; need={}; vide=0
        for k,cs,x0,y0,t in T:
            e=t.result()
            if e is None: vide+=1; continue
            I,Fr=e[0],e[1]; yy,xx=np.nonzero(I); ya,yb,xa,xb=yy.min(),yy.max()+1,xx.min(),xx.max()+1; I,Fr=I[ya:yb,xa:xb],Fr[ya:yb,xa:xb]; X,Y=int(x0+xa),int(y0+ya); bx=(X//2,Y//2,-(-(X+I.shape[1])//2),-(-(Y+I.shape[0])//2)); u=need.get(k,bx); need[k]=(min(u[0],bx[0]),min(u[1],bx[1]),max(u[2],bx[2]),max(u[3],bx[3])); new.append((k,X,Y,I,Fr))
            for c,s in cs: tab[c][s]=-len(new)
        W.append((r,an,vide,pool.submit(write,r,x[0],q,bam0,tab,new,need,nat)))
    for r,an,vide,t in W: rep[r],O[r]=t.result(); rep[r].update(anim=an,vide=vide)
    pool.shutdown(); (H/f'report-corps-{PA}.json').write_text(json.dumps(rep,indent=1)); (H/f'oracle-corps-{PA}.json').write_text(json.dumps(O)); w=[rep[r] for _,r in CORPS]; print(len(w),'feuilles',round(time.time()-t0),'s ; images',sum(v['nouvelles'] for v in w),'vides',sum(v['vide'] for v in w),'BAM',sum(v['bam_bytes'] for v in w)//1024,'Ko ; cadres max',max(v['cadre_max'] for v in w),'avant',max(v['avant_max'] for v in w))
