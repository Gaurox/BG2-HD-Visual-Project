"""Monstres, PNJ : un seul cycle pour la chute et le releve (joue a l'envers) -> images creees retirees de ce cycle ; images de tenue (1/2, dans la liste affichee) gardees : justes dans les deux sens."""
import json,struct,zlib,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
H=Path(__file__).resolve().parent; NONE=65535
def one(x):
    import lames,palette_registry as v6,palette_compact_registry as compact,creature_interp_30fps as rec
    name,ref,g,nb,an,o=x; assert o==0
    raw=(lames.G/name).read_bytes(); meta,planes=compact.expand_metadata(raw); PB=compact.PROFILE_BYTES; assert struct.unpack_from('<8s6I',meta)[1]==7
    n,nc2=struct.unpack_from('<II',meta,72); pos=80+PB; Z=v6.FRAME.size; desc=[meta[pos+k*Z:pos+k*Z+Z] for k in range(n)]; pos+=n*Z; cyc=[]
    for _ in range(nc2): k,=struct.unpack_from('<I',meta,pos); cyc.append(list(struct.unpack_from(f'<{k}I',meta,pos+4))); pos+=4+4*k
    assert pos==len(meta)
    if cyc[-1][:2]!=[NONE,0xf30f]: return ref,name,None,'sans image creee'
    nc=cyc[-1][2]; show,tw=cyc[:nc],cyc[nc:2*nc]; G=[c for c in range(g,min(g+nb,nc)) if any(k!=NONE for k in tw[c])]
    if not G: return ref,name,None,'rien sur ce cycle'
    ote=sum(k!=NONE for c in G for k in tw[c]); vu={k for x in show for k in x}|{k for x in tw for k in x}
    for c in G: tw[c]=[NONE]*len(tw[c])
    reste={k for x in show for k in x}|{k for x in tw for k in x}; keep=[k for k in range(n) if k in reste or k not in vu]; M={k:i for i,k in enumerate(keep)}; M[NONE]=NONE
    off=0; pl=[]
    for d in desc: f=v6.FRAME.unpack(d); k=f[8]+f[266]; pl.append(planes[off:off+k]); off+=k
    assert off==len(planes); show=[[M[k] for k in x] for x in show]; tw=[[M[k] for k in x] for x in tw]
    out=meta[:72]+struct.pack('<II',len(keep),nc2)+meta[80:80+PB]+b''.join(desc[k] for k in keep)+b''.join(struct.pack(f'<I{len(x)}I',len(x),*x) for x in[*show,*tw,[NONE,0xf30f,nc]])
    z=zlib.compress(out,9); blob=struct.pack('<8s4I',compact.MAGIC,10,2,len(z),len(out))+z+b''.join(pl[k] for k in keep); sha,crc,size=rec.file_info(blob); fn=rec.registry.catalog_shard_filename(sha); (H/'shards'/fn).write_bytes(blob)
    ora=''.join(f'{an[2:]} {ref} {c} {s} {k} {tw[c][s] if tw[c][s]!=NONE else -1}\n' for c,x in enumerate(show) for s,k in enumerate(x) if k!=NONE)
    ib=sum(4*v6.FRAME.unpack(desc[k])[0]*v6.FRAME.unpack(desc[k])[1] for k in keep)
    return ref,name,dict(resref=ref,anim=an,sha256=sha,crc32=crc,bytes=size,registry=fn,frames=len(keep),index_bytes=ib,old=name,old_bytes=len(raw),retirees=n-len(keep),emplacements=ote,groupe=[g,nb],genre='monstre'),ora
if __name__=='__main__':
    t=time.time(); C=json.loads((H/'cibles.json').read_text())['monstres']; rep={}; O=[]; saut={}
    with ProcessPoolExecutor(12) as p:
        for ref,name,o,ora in p.map(one,C,chunksize=8):
            if o is None: saut.setdefault(ora,[]).append(ref); continue
            rep[name]=o; O.append(ora)
    (H/'report-monstres.json').write_text(json.dumps(rep,indent=1)); (H/'oracle-monstres.txt').write_text(''.join(O),encoding='ascii',newline='\n')
    print(len(rep),'feuilles',round(time.time()-t),'s ; emplacements retires',sum(v['emplacements'] for v in rep.values()),'images',sum(v['retirees'] for v in rep.values()),'octets',sum(v['old_bytes'] for v in rep.values()),'->',sum(v['bytes'] for v in rep.values()),{k:(len(v),v[:4]) for k,v in saut.items()})
