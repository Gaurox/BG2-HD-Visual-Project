"""LECTURE SEULE. Mesure sur TOUS les registres IEECSXN de la release (V6/V7/V8/V9) : repartition des octets (en-tetes / plans I,F,A,S,M / cycles)
et taille d'un format lossless candidat : en-tetes regroupes + zlib9 ; plans decodes (XPRESS) puis zlib9 par plan, ou zlib9 'solide' par fichier.
Preuve sans perte : chaque plan est re-decompresse et compare. Usage : python sprites_all_measure.py [--limit N] [--lzma-sample N] [--workers N]"""
import hashlib,json,struct,sys,time,zlib,lzma,re
from multiprocessing import Pool
from pathlib import Path
import numpy as np
ROOT=Path('G:/AI/BG2_Upscale'); sys.path.insert(0,str(ROOT/'pipeline/scripts'))
import palette_registry as v6
from palette_q3m_partners import PROFILE_BYTES
FRAME_BYTES=v6.FRAME_BYTES
def parse(raw):
    """-> headers(bytes list), planes [(kind,codec,stored,logical)], cycles bytes. Raises on inconsistency."""
    pos=0
    def take(n):
        nonlocal pos
        assert 0<=n<=len(raw)-pos,'truncated'; d=raw[pos:pos+n]; pos+=n; return d
    hdr=[]; planes=[]; cyc=[]
    fh=take(32); hdr.append(fh); magic,version,scale,count,anim,pid,rule=struct.unpack('<8s6I',fh)
    assert magic==b'IEECSXN\x00' and scale==2 and version in (6,7,8,9),(version,scale)
    for _ in range(count):
        rh=take(48); hdr.append(rh); nf,nc=struct.unpack_from('<II',rh,40)
        if version>=7: hdr.append(take(PROFILE_BYTES))
        for _ in range(nf):
            h=take(FRAME_BYTES); hdr.append(h); w,he,cx,cy,tr,ic,flags,res,si=struct.unpack_from('<HHhhBBBBI',h); sf,fc=struct.unpack_from('<IB',h,560); n=w*he*4
            sa=ac=0; sdf=[]
            if version==8:
                ah=take(8); hdr.append(ah); sa,ac=struct.unpack_from('<IB',ah)
            if version==9:
                sn=(w*2+12)*(he*2+12)
                for length in (sn,sn*4):
                    sh=take(8); hdr.append(sh); sz,sc=struct.unpack_from('<IB',sh); sdf.append((sz,sc,length))
            planes.append(('I',ic,take(si),n))
            if flags: planes.append(('F',fc,take(sf),n))
            if version==8 and res: planes.append(('A',ac,take(sa),n))
            if version==9:
                for k,(sz,sc,length) in zip('SM',sdf): planes.append((k,sc,take(sz),length))
        for _ in range(nc):
            ch=take(4); slots=struct.unpack('<I',ch)[0]; cyc.append(ch); cyc.append(take(slots*4))
    assert pos==len(raw),'trailing bytes'
    return version,pid,hdr,planes,cyc
def work(job):
    path,do_lzma=job; raw=Path(path).read_bytes(); version,pid,hdr,planes,cyc=parse(raw)
    hb=b''.join(hdr)+b''.join(cyc); r={'file':len(raw),'version':version,'profile':pid,'hdr_raw':len(hb),'hdr_z':len(zlib.compress(hb,9)),'frames':sum(1 for p in planes if p[0]=='I')}
    lzp={}; stored={k:0 for k in 'IFASM'}; logical={k:0 for k in 'IFASM'}; zl={k:0 for k in 'IFASM'}; solid={k:[] for k in 'IFASM'}; ok=True
    with v6._Codec(compress=False) as dec:
        for kind,codec,data,n in planes:
            lg=dec.decode(data,n) if codec==1 else data
            assert len(lg)==n
            z=zlib.compress(lg,9); assert zlib.decompress(z)==lg
            if do_lzma: lzp[kind]=lzp.get(kind,0)+min(len(lzma.compress(lg,preset=6)),n)+4
            stored[kind]+=len(data); logical[kind]+=n; zl[kind]+=min(len(z),n)+4; solid[kind].append(lg)
    r['stored']=stored; r['logical']=logical; r['zlib_plane']=zl
    r['zlib_solid']={k:(len(zlib.compress(b''.join(v),9)) if v else 0) for k,v in solid.items()}
    if do_lzma:
        r['lzma_solid']={k:(len(lzma.compress(b''.join(v),preset=6)) if v else 0) for k,v in solid.items()}
        r['lzma_hdr']=len(lzma.compress(hb,preset=6)); r['lzma_plane']=lzp
    r['new_plane']=r['hdr_z']+sum(zl.values()); r['new_solid']=r['hdr_z']+sum(r['zlib_solid'].values())
    return r
if __name__=='__main__':
    a=sys.argv; g=lambda k,d: int(a[a.index(k)+1]) if k in a else d
    limit,lz,workers=g('--limit',0),g('--lzma-sample',150),g('--workers',14)
    ents=json.loads((ROOT/'releases/BG2-HD-Upscale/manifests/content.json').read_bytes())['entries']
    files=sorted(str(ROOT/x['source']) for x in ents if x['kind']=='sprite' and x['destination'].endswith('.registry'))
    if limit: files=files[::max(1,len(files)//limit)][:limit]
    jobs=[(f,i%max(1,len(files)//max(lz,1))==0 if lz else False) for i,f in enumerate(files)]
    print('files',len(files),flush=True); res={}; t0=time.time()
    with Pool(workers) as P:
        for i,(f,r) in enumerate(zip(files,P.imap(work,jobs,chunksize=4)),1):
            res[f]=r
            if i%1000==0: print(i,len(files),f'{time.time()-t0:.0f}s',flush=True)
    out=Path(__file__).with_name('sprites_all_measure.json' if not limit else 'sprites_all_measure_sample.json'); json.dump(res,open(out,'w'))
    tot=lambda k:sum(r[k] for r in res.values()); GB=2**30
    print(f'fichiers {len(res)} | actuel {tot("file")/GB:.3f} Gio | en-tetes bruts {tot("hdr_raw")/GB:.3f} -> zlib {tot("hdr_z")/GB:.3f} Gio')
    for k in 'IFASM':
        s=sum(r['stored'][k] for r in res.values()); l=sum(r['logical'][k] for r in res.values())
        if s or l: print(f'plan {k}: stocke {s/GB:.3f} | logique {l/GB:.3f} | zlib par plan {sum(r["zlib_plane"][k] for r in res.values())/GB:.3f} | zlib solide {sum(r["zlib_solid"][k] for r in res.values())/GB:.3f}')
    print(f'NOUVEAU (en-tetes zlib + zlib par plan) : {tot("new_plane")/GB:.3f} Gio ({100*tot("new_plane")/tot("file"):.1f}%) | solide par fichier : {tot("new_solid")/GB:.3f} Gio ({100*tot("new_solid")/tot("file"):.1f}%)')
    lr=[r for r in res.values() if 'lzma_solid' in r]
    if lr: print(f'echantillon LZMA ({len(lr)} fichiers) : actuel {sum(r["file"] for r in lr)/1e6:.1f} Mo | zlib solide {sum(r["new_solid"] for r in lr)/1e6:.1f} Mo | lzma solide {(sum(sum(r["lzma_solid"].values())+r["lzma_hdr"] for r in lr))/1e6:.1f} Mo | lzma par plan {(sum(sum(r["lzma_plane"].values())+r["lzma_hdr"] for r in lr))/1e6:.1f} Mo')
