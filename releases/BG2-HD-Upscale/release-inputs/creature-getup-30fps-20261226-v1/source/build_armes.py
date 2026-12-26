"""COPIE de toutes-armes-jeu/build.py, releve corrige. Toutes les armes, toutes les animations, 4 tailles : geste 3D commun (recalage pour arcs, arbalete, fronde), cadres natifs elargis (feuille + BAM). N'ecrit que dans ce dossier."""
import json,struct,zlib,sys,hashlib,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent; sys.path.insert(0,str(HERE))
import lames,geste,geste3d,natif,recal_seg,palette_frac_encode as char,palette_registry as v6,palette_compact_registry as compact,creature_interp_30fps as rec
NONE=0xffff; W1=['S0','S1','S3','SC','SS','DD','AX','MC','CL','WH','FL','MS','M2','F0','F1','F2','F3','FS']; W2=['GS','HB','S2','SP','QS','Q2','Q3','Q4']; TIR={'BS':['SA','G1'],'BW':['SA','G1'],'CB':['SX','G1'],'SL':['SS','G1']}
ACT={1:['G1','OG1','A1','A3','A5','A7','A8','A9','OA7','OA8','OA9'],2:['G1','A2','A4','A6']}
REFS=sorted([f'WQ{s}{w}{a}' for f,W in((1,W1),(2,W2)) for w in W for s in 'SMNL' for a in ACT[f]]+[f'WQ{s}{w}{a}' for w,A in TIR.items() for s in 'SMNL' for a in A],key=lambda r:'G1' not in r)
decode,encode,rawbam=natif.decode,natif.encode,natif.rawbam
def job(ref):
    r=lames.load(ref); nc=r['cycles'][-1][2]; frames,cyc,lookup,pal,tr=decode(rawbam(ref)); nf=len(frames); nat=[list(lookup[s:s+n]) for n,s in cyc][:nc]
    size,w,act=ref[2],ref[3:5],ref[5:]; tir=w in TIR; _,hs,loop=natif.cycles(ref,r,(frames,cyc,lookup,pal,tr)); rythme=nat
    if w in('F2','FS') and act in('G1','OG1'): rythme=natif.cycles(f'WQ{size}S3{act}',lames.load(f'WQ{size}S3{act}'))[0]   # flamme animee : images toutes differentes, memes poses que les autres
    ten=natif.tenues(rythme,loop); old=None
    if tir: R=recal_seg.load(ref)
    else: T=geste.table(size,w,act); D3=geste3d.dirs(size,w,act); rho=geste3d.prise(r['frames'],D3,nat,range(nc))
    for run in(lames.H,lames.P):
        j=run/'per-ref'/f'{ref}.json'
        if j.exists():
            o=json.loads(j.read_bytes()).get('output')
            if o and (lames.G/o['registry']).exists(): old=o; break
    meta,_=compact.expand_metadata((lames.G/old['registry']).read_bytes()); PB=compact.PROFILE_BYTES
    mids=[]; need={}; perdu=vide=grave=0
    for c in range(nc):
        n=len(nat[c]); lp=c in loop; cy=nat[c]*3 if lp else nat[c]; po=rythme[c]*3 if lp else rythme[c]; z=n if lp else 0; J=[]
        for h in range(n):
            if (c,h) in ten: J+=[(h-1,h-1,h+1,.25,0),(h,h if nat[c][h]!=nat[c][h-1] else h-1,h+1,.5,1),(h,h if nat[c][h]!=nat[c][h-1] else h-1,h+1,.75,0)]
            elif (c,h+1) not in ten and (h+1<n or lp): J.append((h,h,h+1,.5,0))
        if not tir and J:
            g=c//9; pad=lambda v:(list(v)+[None]*n)[:n]; Tc=pad(T[c]); Dg=pad(D3[g]); Tc=Tc*3 if lp else Tc; Dc={g:Dg*3 if lp else Dg}
        for s,ia,ib,t,half in J:
            ia+=z; ib+=z; k,l=cy[ia],cy[ib]; s+=81<=c<90; own=nat[c][s]   # cycles 81-89 joues a l'envers
            if k==l or (81<=c<90 and s==2): continue   # penche -> debout : trop grand mouvement
            if tir: o=recal_seg.draw(r['frames'],R,k,l,t)
            else:
                ip,iq=ia,ib
                while ip>=0 and po[ip]==po[ia]: ip-=1
                while iq<len(po) and po[iq]==po[ib]: iq+=1
                o=None if Tc[ia] is None or Tc[ib] is None else geste3d.draw(r['frames'],Dc,cy,c,rho,ia,ib,ip if ip>=0 else None,iq if iq<len(po) else None,t,T=Tc)
            if o is None or not (o[0]>=2).any(): vide+=1; grave+=min((r['frames'][q]['I']>=2).sum() for q in(k,l))>40; continue
            I,F,(x0,y0)=o[:3]; y,x=np.nonzero(I); I,F=I[y.min():y.max()+1,x.min():x.max()+1],F[y.min():y.max()+1,x.min():x.max()+1]; x0+=int(x.min()); y0+=int(y.min())
            box=(x0//2,y0//2,-(-(x0+I.shape[1])//2),-(-(y0+I.shape[0])//2)); u=need.get(own,box); need[own]=(min(u[0],box[0]),min(u[1],box[1]),max(u[2],box[2]),max(u[3],box[3])); mids.append((c,s,own,I,F,x0,y0,half))
            perdu+=(I>=2).sum()<.5*min((r['frames'][k]['I']>=2).sum(),(r['frames'][l]['I']>=2).sum())
    mids.sort(key=lambda m:-m[7])   # images a mi-chemin des tenues juste apres les images d'origine
    geo=[]; nd=[]
    for k,(w,h,x,y,a) in enumerate(frames):
        assert tuple(r['frames'][k]['geometry'][:4])==(w,h,x,y),(ref,k)
        L=(-x,-y,w-x,h-y); u=need.get(k,L); L2=(min(L[0],u[0]),min(L[1],u[1]),max(L[2],u[2]),max(L[3],u[3])); WW,H=L2[2]-L2[0],L2[3]-L2[1]; X,Y=-L2[0],-L2[1]
        p=np.full((H,WW),tr,np.uint8); p[Y-y:Y-y+h,X-x:X-x+w]=a; geo.append((WW,H,X,Y)); nd.append((WW,H,X,Y,p))
    bam=encode(nd,cyc,lookup,pal,tr); src=hashlib.sha256(bam).digest(); (HERE/'bam'/f'{ref}.BAM').write_bytes(bam)
    chk,cy2,lk2,pal2,_=decode(bam); assert (cy2,lk2,pal2)==(cyc,lookup,pal)
    for (w,h,x,y,a),(WW,H,X,Y,p) in zip(frames,chk):
        t=p.copy(); assert np.array_equal(t[Y-y:Y-y+h,X-x:X-x+w],a); t[Y-y:Y-y+h,X-x:X-x+w]=tr; assert (t==tr).all()
    out=bytearray(meta[:32]); out+=struct.pack('<8s32sII',ref.encode().ljust(8,b'\0'),src,nf+len(mids),2*nc+1)+meta[80:80+PB]; planes=bytearray(); ib=0
    def add(WW,H,X,Y,t,I,F,dep,reps):
        nonlocal ib
        fl=int(bool(F.any())); enc=[]; code=[]
        for plain in(I.tobytes(),F.tobytes() if fl else b''):
            z=zlib.compress(plain,9) if plain else b''; use=len(z)<len(plain); enc.append(z if use else plain); code.append(2 if use else 0)
        out.extend(v6.FRAME.pack(WW,H,X,Y,t,code[0],fl,0,len(enc[0]),*[int(v) for v in reps],bytes(dep),len(enc[1]),code[1])); planes.extend(enc[0]+enc[1]); ib+=4*WW*H
    for k in range(nf):
        f=r['frames'][k]; w,h,x,y,t=f['geometry']; WW,H,X,Y=geo[k]; I=np.zeros((2*H,2*WW),np.uint8); F=I.copy(); dy,dx=Y-y,X-x
        I[2*dy:2*dy+2*h,2*dx:2*dx+2*w]=f['I']; F[2*dy:2*dy+2*h,2*dx:2*dx+2*w]=f['F']
        reps=np.array(f['representatives'],np.uint32); ok=reps!=NONE; q=reps[ok]; reps[ok]=(q//w+dy)*WW+q%w+dx; px=nd[k][4].reshape(-1)
        if (WW,H)!=(w,h): reps[tr]=int(np.flatnonzero(px==tr)[0])
        assert all(px[v]==i for i,v in enumerate(reps) if v!=NONE),(ref,k)
        dep=bytearray(f['dep'] if isinstance(f['dep'],bytes) else np.asarray(f['dep'],np.uint8).tobytes()); dep[0]|=int((I==0).any())   # la marge ajoute l'index 0
        add(WW,H,X,Y,t,I,F,bytes(dep),reps)
    table=[[NONE]*len(c) for c in nat]; show=[list(c) for c in nat]
    for n,(c,s,k,a,b,x0,y0,half) in enumerate(mids):
        WW,H,X,Y=geo[k]; i=np.zeros((2*H,2*WW),np.uint8); f=i.copy(); y,x=y0+2*Y,x0+2*X; assert y>=0 and x>=0 and y+a.shape[0]<=2*H and x+a.shape[1]<=2*WW,(ref,c,s); i[y:y+a.shape[0],x:x+a.shape[1]]=a; f[y:y+a.shape[0],x:x+a.shape[1]]=b
        dep=char.dependency_mask(i,f); char.check_contract(i,i,f,dep); add(WW,H,X,Y,r['frames'][k]['geometry'][4],i,f,dep.tobytes(),rec.representatives(i,WW,H)); (show if half else table)[c][s]=nf+n
    for cy in [*show,*table,[NONE,0xf30f,nc]]: out+=struct.pack(f'<I{len(cy)}I',len(cy),*cy)
    z=zlib.compress(bytes(out),9); blob=struct.pack('<8s4I',compact.MAGIC,10,2,len(z),len(out))+z+planes; sha,crc,size=rec.file_info(blob)
    name=rec.registry.catalog_shard_filename(sha); (HERE/'shards'/name).write_bytes(blob)
    oracle=''.join(f'@ {ref} {c} {s} {k} {table[c][s] if table[c][s]!=NONE else -1}\n' for c,cy in enumerate(show) for s,k in enumerate(cy))
    return ref,dict(old_sheet=old['sha256'],sha256=sha,crc32=crc,bytes=size,old_bytes=old['bytes'],registry=name,frames=nf+len(mids),index_bytes=ib,intercalees=len(mids),sans=int(vide),graves=int(grave),perdues=int(perdu),bam_sha256=hashlib.sha256(bam).hexdigest().upper(),bam_bytes=len(bam),
      cadre_max=[int(max(g[0] for g in geo)),int(max(g[1] for g in geo))],cadre_max_avant=[max(f[0] for f in frames),max(f[1] for f in frames)]),oracle
if __name__=='__main__':
    t=time.time(); refs=[x for x in REFS if len(sys.argv)<2 or x in sys.argv[1:]]
    with ProcessPoolExecutor(12) as e: R=list(e.map(job,refs))
    rep={a:b for a,b,_ in R}; (HERE/'report-armes.json').write_text(json.dumps(rep,indent=1),encoding='utf-8'); (HERE/'oracle-armes.txt').write_text(''.join(o for *_,o in R),encoding='ascii',newline='\n')
    S=lambda k:sum(v[k] for v in rep.values()); print(len(rep),'feuilles en',round(time.time()-t),'s ; intercalees',S('intercalees'),'perdues',S('perdues'),'sans',S('sans'),'dont visibles',S('graves'),'; octets',S('old_bytes'),'->',S('bytes'),'; BAM',S('bam_bytes'),'; cadre max',max(max(v['cadre_max']) for v in rep.values()),'avant',max(max(v['cadre_max_avant']) for v in rep.values()))
