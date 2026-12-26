"""Corps, casques, boucliers : cycles 81-89 (releve joue a l'envers), image creee au slot s = milieu(s, s-1) au cadre du slot s.
Monstres : cycle partage chute/releve -> images creees retirees. Feuilles nettoyees des images devenues inutiles."""
import json,struct,zlib,sys,time,importlib.util,collections
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
R=Path.cwd(); H=Path(__file__).resolve().parent; NONE=65535
sys.path[:0]=[str(R/'pipeline/recipes/character-rife-6110-20261214-v1')]
import cat,natif,lames,palette_registry as v6,palette_compact_registry as compact,creature_interp_30fps as rec
def mod(n,p): s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
D=cat.index()
CORPS=[(a,r) for a in('0x6110','0x6100','0x5002','0x6311') for r in sorted(D[a]) if r.startswith('C') and r.endswith('G19')]+[(a,f'WQ{s}{w}G1') for a,s in(('0x5002','S'),('0x6311','M'),('0x6110','N'),('0x6100','L')) for w in('C2','J8')]
MONSTRES=[('0x9000','MOGRG3',16,8),('0x9000','MOGRG3E',16,8),('0x7F05','MDJIG14',36,9),('0x7302','MEAEG14',36,9),('0x7000','MOGHG1',32,8),('0x7000','MOGHG1E',32,8)]+[('0x8000',r,32,8) for r in sorted(D['0x8000']) if r.endswith(('G1','G1E'))]+[('0xC800',r,32,8) for r in sorted(D['0xC800'])]
def write(ref,name,nf,tables,new):
    """tables {cycle: table}, images nouvelles numerotees -1,-2..."""
    raw=(lames.G/name).read_bytes(); meta,planes=compact.expand_metadata(raw); PB=compact.PROFILE_BYTES; assert struct.unpack_from('<8s6I',meta)[1]==7
    n,nc2=struct.unpack_from('<II',meta,72); pos=80+PB; Z=v6.FRAME.size; desc=[meta[pos+k*Z:pos+k*Z+Z] for k in range(n)]; pos+=n*Z; cyc=[]
    for _ in range(nc2): k,=struct.unpack_from('<I',meta,pos); cyc.append(list(struct.unpack_from(f'<{k}I',meta,pos+4))); pos+=4+4*k
    assert pos==len(meta) and cyc[-1][:2]==[NONE,0xf30f]; nc=cyc[-1][2]; off=0; pl=[]
    for d in desc: f=v6.FRAME.unpack(d); k=f[8]+f[266]; pl.append(planes[off:off+k]); off+=k
    assert off==len(planes); show,tw=cyc[:nc],cyc[nc:2*nc]; avant=[list(t) for t in tw]
    for c,t in tables.items(): assert len(t)==len(show[c]); tw[c]=t
    used={k for x in(*show,*tw) for k in x if k!=NONE and k>=nf}; keep=list(range(nf))+[k for k in range(nf,n) if k in used]; M={k:i for i,k in enumerate(keep)}; M.update({-1-i:len(keep)+i for i in range(len(new))}); M[NONE]=NONE
    d2=[desc[k] for k in keep]+[d for d,_ in new]; p2=[pl[k] for k in keep]+[p for _,p in new]; show=[[M[k] for k in x] for x in show]; tw=[[M[k] for k in x] for x in tw]
    out=meta[:72]+struct.pack('<II',len(d2),nc2)+meta[80:80+PB]+b''.join(d2)+b''.join(struct.pack(f'<I{len(x)}I',len(x),*x) for x in[*show,*tw,[NONE,0xf30f,nc]])
    z=zlib.compress(out,9); blob=struct.pack('<8s4I',compact.MAGIC,10,2,len(z),len(out))+z+b''.join(p2); sha,crc,size=rec.file_info(blob); fn=rec.registry.catalog_shard_filename(sha); (H/'shards'/fn).write_bytes(blob)
    ora=''.join(f'@ {ref} {c} {s} {k} {tw[c][s] if tw[c][s]!=NONE else -1}\n' for c,x in enumerate(show) for s,k in enumerate(x))
    ib=sum(4*v6.FRAME.unpack(d)[0]*v6.FRAME.unpack(d)[1] for d in d2)
    return dict(sha256=sha,crc32=crc,bytes=size,registry=fn,frames=len(d2),index_bytes=ib,old=name,old_bytes=len(raw),nouvelles=len(new),retirees=n-len(keep)),ora
if __name__=='__main__':
    t0=time.time(); rep={}; O={}
    for an,r,g,nb in MONSTRES:
        x=D[an][r]; q=cat.load(x[0],x[2]); nat,h,_=natif.cycles(r,q); nf=len(natif.decode(natif.rawbam(r))[0]); assert not any(c in range(g,g+nb) for c,s in h)
        rep[r],O[r]=write(r,x[0],nf,{c:[NONE]*len(nat[c]) for c in range(g,min(g+nb,len(nat)))},[]); rep[r]['anim']=an
    print(len(rep),'feuilles monstres',round(time.time()-t0),'s',flush=True)
    import torch; P=mod('produce_6110',R/'pipeline/recipes/character-rife-6110-20261214-v1/produce.py'); PK=mod('pack',R/'pipeline/recipes/character-rife-pack-20261215-v1/produce.py')
    _,_,fitting,colors,_=P.palette_data(); fit=P.Fit(fitting); lut=torch.from_numpy(colors).to(device='cuda',dtype=torch.float32).div_(255); E={}; pool=ThreadPoolExecutor(8)
    for an,r in CORPS:
        if r not in D[an]: print('absente',r); continue
        x=D[an][r]; q=cat.load(x[0],x[2]); nat,h,_=natif.cycles(r,q); nc=len(nat); nf=len(natif.decode(natif.rawbam(r))[0]); tw=q['cycles'][nc:2*nc]; J={}; tab={}
        F=lambda k:(tuple(q['frames'][k]['geometry']),q['frames'][k]['I'],q['frames'][k]['F'])
        for c in range(81,90):
            tab[c]=[NONE]*len(nat[c])
            for s in range(1,len(nat[c])):
                if tw[c][s-1]!=NONE: J.setdefault((nat[c][s],nat[c][s-1]),[]).append((c,s))
        T=[]
        for (k,l),cs in J.items():
            a5,b5=(*F(k),None,True),(*F(l),None,True); size,ox,oy,box=P.pair_geometry(a5[0],b5[0])
            if size==320: size,ox,oy=384,ox+32,oy+32; box=tuple(slice(v.start+32,v.stop+32) for v in box)
            if size not in E: E[size]=P.Motion(size,lut)
            a,b=P.make_canvas(a5,size,ox,oy),P.make_canvas(b5,size,ox,oy); sy,sx=box; mid=E[size].run(a,b,box); w,h2,x0,y0,_=a5[0]; px,py=ox-2*x0-sx.start,oy-2*y0-sy.start
            T.append((cs,a5[0],pool.submit(P.finish,fit,colors,a5,(a[0][sy,sx],a[1][sy,sx]),(b[0][sy,sx],b[1][sy,sx]),(slice(py,py+2*h2),slice(px,px+2*w)),mid)))
        new=[]; vide=0
        for cs,g,t in T:
            e=t.result()
            if e is None: vide+=1; continue
            new.append(PK.encode(g,e))
            for c,s in cs: tab[c][s]=-len(new)
        rep[r],O[r]=write(r,x[0],nf,tab,new); rep[r].update(anim=an,vide=vide)
    pool.shutdown(); (H/'report-corps.json').write_text(json.dumps(rep,indent=1)); (H/'oracle-corps.json').write_text(json.dumps(O))
    print(len(rep),'feuilles',round(time.time()-t0),'s ; nouvelles',sum(v['nouvelles'] for v in rep.values()),'vides',sum(v.get('vide',0) for v in rep.values()),'retirees',sum(v['retirees'] for v in rep.values()))
