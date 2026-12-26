"""Essai WQMS3{A1,A3,A5} : intercalees par rotation de la lame, cadres natifs elargis (feuille + BAM). N'ecrit que dans ce dossier."""
import json,struct,zlib,sys,hashlib,ctypes
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
import lames,rot,bg2lib,palette_frac_encode as char,palette_registry as v6,palette_compact_registry as compact,creature_interp_30fps as rec
import run_creature_sprite_x2 as reg
NONE=0xffff; C=rot.C; REFS=('WQMS3A1','WQMS3A3','WQMS3A5')
b,res=bg2lib.load_key(); LOC={n.upper():x for n,t,x in res if t==0x3e8}
def rawbam(ref):
    d=bg2lib.resolve_resource(b,LOC[ref])[0]; return zlib.decompress(d[12:]) if d[:4]==b'BAMC' else d
def decode(d):
    n,nc,tr=struct.unpack_from('<HBB',d,8); fo,po,lo=struct.unpack_from('<III',d,12); out=[]
    for k in range(n):
        w,h,x,y,o=struct.unpack_from('<HHhhI',d,fo+12*k); rle=not o>>31; o&=0x7fffffff
        if not rle: px=d[o:o+w*h]
        else:
            px=bytearray()
            while len(px)<w*h:
                v=d[o]; o+=1
                if v==tr: px+=bytes([tr])*(d[o]+1); o+=1
                else: px.append(v)
        out.append((w,h,x,y,np.frombuffer(bytes(px[:w*h]),np.uint8).reshape(h,w)))
    cyc=[struct.unpack_from('<HH',d,fo+12*n+4*k) for k in range(nc)]; m=max(a+s for a,s in cyc)
    return out,cyc,struct.unpack_from(f'<{m}H',d,lo),d[po:po+1024],tr
def encode(frames,cyc,lookup,pal,tr):
    n,nc=len(frames),len(cyc); fo=24; po=fo+12*n+4*nc; lo=po+1024; data=lo+2*len(lookup); body=bytearray(); ent=b''
    for w,h,x,y,a in frames:
        px=a.tobytes(); r=bytearray(); i=0
        while i<len(px):
            if px[i]==tr:
                j=i
                while j<len(px) and px[j]==tr and j-i<256: j+=1
                r+=bytes([tr,j-i-1]); i=j
            else: r.append(px[i]); i+=1
        ent+=struct.pack('<HHhhI',w,h,x,y,data+len(body)); body+=r
    return b'BAM V1  '+struct.pack('<HBB4I',n,nc,tr,fo,po,lo,0)[:16]+ent+b''.join(struct.pack('<HH',*c) for c in cyc)+pal+struct.pack(f'<{len(lookup)}H',*lookup)+bytes(body)
report={}
for ref in REFS:
    r=lames.load(ref); nc=r['cycles'][-1][2]; nat=r['cycles'][:nc]; nf=max(max(c) for c in nat)+1; frames,cyc,lookup,pal,tr=decode(rawbam(ref)); nf=len(frames)
    old=json.loads((lames.P/'per-ref'/f'{ref}.json').read_bytes())['output']; meta,_=compact.expand_metadata((lames.G/old['registry']).read_bytes()); PB=compact.PROFILE_BYTES
    # 1. intercalees et cadres necessaires (unites logiques, relatives au centre)
    mids=[]; need={}
    for c in range(nc):
        for s,I,F,q,kind in rot.compute(r,c):
            k,j=nat[c][s],nat[c][s+1]
            if I is None or k==j or not (I>=2).any(): continue
            y,x=np.nonzero(I); box=((x.min()-C)//2,(y.min()-C)//2,(x.max()-C)//2+1,(y.max()-C)//2+1)
            u=need.get(k,box); need[k]=(min(u[0],box[0]),min(u[1],box[1]),max(u[2],box[2]),max(u[3],box[3])); mids.append((c,s,k,I,F,kind))
    geo=[]; nd=[]
    for k,(w,h,x,y,a) in enumerate(frames):
        assert r['frames'][k]['geometry'][:4]==(w,h,x,y),(ref,k)
        L=(-x,-y,w-x,h-y); u=need.get(k,L); L2=(min(L[0],u[0]),min(L[1],u[1]),max(L[2],u[2]),max(L[3],u[3])); W,H=L2[2]-L2[0],L2[3]-L2[1]; X,Y=-L2[0],-L2[1]
        p=np.full((H,W),tr,np.uint8); p[Y-y:Y-y+h,X-x:X-x+w]=a; geo.append((W,H,X,Y)); nd.append((W,H,X,Y,p))
    bam=encode(nd,cyc,lookup,pal,tr); src=hashlib.sha256(bam).digest(); (HERE/'bam'/f'{ref}.BAM').write_bytes(bam)
    # controle BAM : meme image pixel pour pixel, au meme endroit
    chk,cy2,lk2,pal2,_=decode(bam); assert (cy2,lk2,pal2)==(cyc,lookup,pal)
    for (w,h,x,y,a),(W,H,X,Y,p) in zip(frames,chk):
        t=p.copy(); assert np.array_equal(t[Y-y:Y-y+h,X-x:X-x+w],a); t[Y-y:Y-y+h,X-x:X-x+w]=tr; assert (t==tr).all()
    # 2. feuille
    out=bytearray(meta[:32]); out+=struct.pack('<8s32sII',ref.encode().ljust(8,b'\0'),src,nf+len(mids),2*nc+1)+meta[80:80+PB]; planes=bytearray(); ib=0
    def add(W,H,X,Y,t,I,F,dep,reps):
        global ib
        fl=int(bool(F.any())); enc=[]; code=[]
        for plain in(I.tobytes(),F.tobytes() if fl else b''):
            z=zlib.compress(plain,9) if plain else b''; use=len(z)<len(plain); enc.append(z if use else plain); code.append(2 if use else 0)
        out.extend(v6.FRAME.pack(W,H,X,Y,t,code[0],fl,0,len(enc[0]),*[int(v) for v in reps],bytes(dep),len(enc[1]),code[1])); planes.extend(enc[0]+enc[1]); ib+=4*W*H
    for k in range(nf):
        f=r['frames'][k]; w,h,x,y,t=f['geometry']; W,H,X,Y=geo[k]; I=np.zeros((2*H,2*W),np.uint8); F=I.copy(); dy,dx=Y-y,X-x
        I[2*dy:2*dy+2*h,2*dx:2*dx+2*w]=f['I']; F[2*dy:2*dy+2*h,2*dx:2*dx+2*w]=f['F']
        reps=np.array(f['representatives'],np.uint32); ok=reps!=NONE; q=reps[ok]; reps[ok]=(q//w+dy)*W+q%w+dx
        if (W,H)!=(w,h): reps[tr]=int(np.flatnonzero(nd[k][4].reshape(-1)==tr)[0])
        px=nd[k][4].reshape(-1); assert all(px[v]==i for i,v in enumerate(reps) if v!=NONE),(ref,k)
        add(W,H,X,Y,t,I,F,np.asarray(f['dep'],np.uint8).tobytes() if not isinstance(f['dep'],bytes) else f['dep'],reps)
    table=[[NONE]*len(c) for c in nat]; tot=cut=0
    for n,(c,s,k,I,F,kind) in enumerate(mids):
        W,H,X,Y=geo[k]; sl=(slice(C-2*Y,C-2*Y+2*H),slice(C-2*X,C-2*X+2*W)); i,f=I[sl].copy(),F[sl].copy(); tot+=int((I>=2).sum()); cut+=int((I>=2).sum()-(i>=2).sum())
        dep=char.dependency_mask(i,f); char.check_contract(i,i,f,dep); add(W,H,X,Y,r['frames'][k]['geometry'][4],i,f,dep.tobytes(),rec.representatives(i,W,H)); table[c][s]=nf+n
    for cy in [*nat,*table,[NONE,0xf30f,nc]]: out+=struct.pack(f'<I{len(cy)}I',len(cy),*cy)
    z=zlib.compress(bytes(out),9); blob=struct.pack('<8s4I',compact.MAGIC,10,2,len(z),len(out))+z+planes; sha,crc,size=rec.file_info(blob)
    name=rec.registry.catalog_shard_filename(sha); (HERE/'shards'/name).write_bytes(blob)
    (HERE/f'{ref}.oracle').write_text(''.join(f'6311 {ref} {c} {s} {k} {table[c][s] if table[c][s]!=NONE else -1}\n' for c,cy in enumerate(nat) for s,k in enumerate(cy)),encoding='ascii',newline='\n')
    report[ref]=dict(old_sheet=old['sha256'],sha256=sha,crc32=crc,bytes=size,old_bytes=old['bytes'],registry=name,frames=nf+len(mids),index_bytes=ib,intercalees=len(mids),pixels_coupes=cut,pixels=tot,bam_sha256=src.hex().upper(),
      cadre_max=[max(g[0] for g in geo),max(g[1] for g in geo)],cadre_max_avant=[max(f[0] for f in frames),max(f[1] for f in frames)],kinds={q:sum(m[5]==q for m in mids) for q in {m[5] for m in mids}})
(HERE/'report.json').write_text(json.dumps(report,indent=1,default=int),encoding='utf-8'); print(json.dumps(report,indent=1,default=int))
