"""RDO-lite T=32 (10 voisins) sur toutes les pages PVRZ de maps de content.json. Sortie hors release : run/pages/<SHA256 source>.PVRZ.

Lecture seule des sources et du jeu. Reprise possible (pages deja produites ignorees).
  python -B pipeline/recipes/map-rdo-t32-20261122-v1/build.py [--workers N] [--limit N]
Sources : fichier de content.json ; pour les entrees issues du zip de partage, run/restored/override/<NOM> de
pipeline/recipes/map-original-sharing-20261121-v1 (SHA verifie contre content.json).
"""
import argparse,hashlib,json,struct,sys,time,zlib
from multiprocessing import Pool
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3]; HERE=Path(__file__).resolve().parent; RUN=HERE/'run'
CONTENT=ROOT/'releases/BG2-HD-Upscale/manifests/content.json'
RESTORED=ROOT/'pipeline/recipes/map-original-sharing-20261121-v1/run/restored/override'
T=32.0; OFFSETS=(1,'W',2,'W+1',3,4,'W-1','2W','W+2','3W')
sys.path.insert(0,str(ROOT/'docs/measurements/installer-size-20261122-v1'))
from rdo_lite import dec_color,dec_alpha
def sha(b): return hashlib.sha256(b).hexdigest().upper()
def rdo(b):
    raw=zlib.decompress(b[4:]); assert struct.unpack_from('<I',b,0)[0]==len(raw)
    pf=struct.unpack_from('<Q',raw,8)[0]
    if pf not in (7,11): return None,None,'format'
    h,w=struct.unpack_from('<II',raw,24); meta=struct.unpack_from('<I',raw,48)[0]
    off=52+meta; body=raw[off:]; bs=8 if pf==7 else 16; nb=len(body)//bs
    blk=np.frombuffer(body[:nb*bs],np.uint8).reshape(nb,bs).copy()
    dec=lambda x: dec_color(x[:,bs-8:]) if bs==8 else np.concatenate([dec_color(x[:,8:]),dec_alpha(x[:,:8])],2)
    D=dec(blk); cur=blk.copy(); curD=D.copy(); wb=w//4
    for o in (1,wb,2,wb+1,3,4,wb-1,2*wb,wb+2,3*wb):
        idx=np.arange(o,nb); cand=cur[idx-o]; candD=curD[idx-o]
        e=((candD-D[idx])**2).mean((1,2)); ok=(e<=T)&(~(cur[idx]==cand).all(1)); sel=idx[ok]; cur[sel]=cand[ok]; curD[sel]=candD[ok]
    mse=float(((curD-D)**2).mean()); ps=10*np.log10(255**2/mse) if mse>0 else 99.0
    new=raw[:off]+cur.tobytes()+body[nb*bs:]
    out=struct.pack('<I',len(new))+zlib.compress(new,9)
    return out,float(ps),'fmt%d'%pf
def work(job):
    key,src_kind,src,names=job
    dest=RUN/'pages'/f'{key}.PVRZ'
    if dest.exists(): return key,'skipped',None,None,None
    path=(ROOT/src) if src_kind=='file' else (RESTORED/src)
    b=path.read_bytes()
    if sha(b)!=key: return key,'sha-mismatch',None,None,None
    out,ps,fmt=rdo(b)
    if out is None: return key,'unsupported-'+fmt,len(b),None,None
    # no gain: keep original bytes rather than a larger file
    if len(out)>=len(b): out=b
    tmp=dest.with_suffix('.tmp'); tmp.write_bytes(out); tmp.replace(dest)
    return key,'ok',len(b),len(out),ps
def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--workers',type=int,default=10); ap.add_argument('--limit',type=int,default=0); a=ap.parse_args()
    (RUN/'pages').mkdir(parents=True,exist_ok=True)
    entries=json.loads(CONTENT.read_bytes())['entries']; jobs={}; names={}
    for x in entries:
        if x['kind']!='map' or not x['destination'].lower().endswith('.pvrz'): continue
        k=x['sha256'].upper(); names.setdefault(k,[]).append(x['destination'])
        if k in jobs: continue
        if x['source'].lower().endswith('.zip'): jobs[k]=(k,'restored',Path(x['destination']).name,None)
        else: jobs[k]=(k,'file',x['source'],None)
    J=list(jobs.values()); J=J[:a.limit] if a.limit else J
    print('unique pages',len(J),'entries',sum(len(v) for v in names.values()),flush=True)
    res={}; t0=time.time(); b0=b1=0
    with Pool(a.workers) as P:
        for i,(k,st,b,o,ps) in enumerate(P.imap_unordered(work,J,chunksize=4),1):
            res[k]={'status':st,'bytes':b,'new_bytes':o,'psnr':ps,'destinations':names[k]}
            if st=='ok': b0+=b; b1+=o
            if i%100==0 or i==len(J): print(f'{i}/{len(J)} {time.time()-t0:.0f}s  size {100*b1/max(b0,1):.1f}%',flush=True)
    ok=[v for v in res.values() if v['status']=='ok']
    summary={'threshold':T,'candidates':10,'pages':len(J),'ok':len(ok),'by_status':{s:sum(1 for v in res.values() if v['status']==s) for s in {v['status'] for v in res.values()}},
             'bytes_before':b0,'bytes_after':b1,'psnr_min':min((v['psnr'] for v in ok),default=None),'psnr_mean':sum(v['psnr'] for v in ok)/max(len(ok),1),
             'psnr_below_34':[k for k,v in res.items() if v['status']=='ok' and v['psnr']<34]}
    (RUN/'results.json').write_text(json.dumps({'summary':summary,'pages':res},indent=1))
    print(json.dumps(summary,indent=1))
if __name__=='__main__': main()
