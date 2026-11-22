"""Reversible in-game test on the whole AR3000: all area-animation resources at simulated x2, map pages with RDO-lite.
Complements am3000a_x2sim.py (AM3000A already done there; keep it installed).
Not touched: shared lake overlay pages YT*30* (shared with AR6300, already x2), TIS/WED.
Usage: python ar3000_full_test.py install|restore|status   (game and InfinityLoader closed)
"""
import hashlib,json,os,shutil,struct,subprocess,sys,zipfile,zlib
import numpy as np
from pathlib import Path
from PIL import Image
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts'); sys.path.insert(0,'G:/AI/BG2_Upscale/docs/measurements/installer-size-20261122-v1')
from workspace_paths import get_path
from rdo_lite import dec_color,dec_alpha
GAME=Path(get_path('bg2ee_game_root')); AREA=GAME/'iee-assets/areas/AR3000'; OVR=GAME/'override'
BK=GAME/'iee-qa-backups/optim-test-ar3000-full-20261122-v1'; RECEIPT=BK/'receipt.json'
PACK='G:/AI/BG2_Upscale/pipeline/recipes/area-animation-tiles-20261121-v1/run/area-animations-tiled-test.zip'
THR=16.0
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def closed():
    out=subprocess.run(['tasklist'],capture_output=True,text=True).stdout.lower()
    return not any(n in out for n in ('baldur','infinityloader'))
def sim_frame(raw,w,h):
    a=np.frombuffer(raw,np.uint8).reshape(h,w,4); lw,lh=max(1,w//2),max(1,h//2)
    ch=[Image.fromarray(a[...,c]).resize((lw,lh),Image.BOX).resize((w,h),Image.BILINEAR) for c in range(4)]
    return np.stack([np.asarray(c) for c in ch],-1).astype(np.uint8).tobytes()
def rdo_page(b,T):
    raw=zlib.decompress(b[4:]); assert struct.unpack_from('<I',b,0)[0]==len(raw)
    pf=struct.unpack_from('<Q',raw,8)[0]; h,w=struct.unpack_from('<II',raw,24); meta=struct.unpack_from('<I',raw,48)[0]
    off=52+meta; body=raw[off:]; bs=8 if pf==7 else 16; nb=len(body)//bs
    blk=np.frombuffer(body[:nb*bs],np.uint8).reshape(nb,bs).copy()
    dec=lambda x: dec_color(x[:,bs-8:]) if bs==8 else np.concatenate([dec_color(x[:,8:]),dec_alpha(x[:,:8])],2)
    D=dec(blk); cur=blk.copy(); curD=D.copy(); wb=w//4
    for o in (1,wb,2,wb+1):
        idx=np.arange(o,nb); cand=cur[idx-o]; candD=curD[idx-o]
        e=((candD-curD[idx])**2).mean((1,2)); ok=(e<=T)&(~(cur[idx]==cand).all(1)); sel=idx[ok]
        cur[sel]=cand[ok]; curD[sel]=candD[ok]
    mse=((curD-D)**2).mean(); psnr=float(10*np.log10(255**2/mse)) if mse>0 else 99.0
    new=raw[:off]+cur.tobytes()+body[nb*bs:]
    return struct.pack('<I',len(new))+zlib.compress(new,9),psnr
def targets():
    z=zipfile.ZipFile(PACK); j=json.loads(z.read('iee-assets/areas/AR3000/manifest.json'))
    fr=[(f['asset'],*f['physical_size_x4']) for r in j['resources'] if r['resref']!='AM3000A' for f in r['frames']]
    pages=[f'A3000{i:02d}.PVRZ' for i in range(42)]
    return fr,pages
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'; assert not BK.exists(),'sauvegarde deja presente'
    fr,pages=targets(); BK.mkdir(parents=True); (BK/'frames').mkdir(); (BK/'pages').mkdir()
    rec={'frames':{},'pages':{},'threshold':THR}
    for n,w,h in fr:
        p=AREA/n; assert p.exists() and p.stat().st_size==w*h*4,n
        shutil.copy2(p,BK/'frames'/n); rec['frames'][n]={'orig':sha(p)}
    for n in pages:
        p=OVR/n; assert p.exists(),n; shutil.copy2(p,BK/'pages'/n); rec['pages'][n]={'orig':sha(p),'bytes':p.stat().st_size}
    for n,w,h in fr:
        p=AREA/n; new=sim_frame(p.read_bytes(),w,h); t=p.with_suffix('.tmp'); t.write_bytes(new); os.replace(t,p); rec['frames'][n]['new']=sha(p)
    tot0=tot1=0; ps=[]
    for n in pages:
        p=OVR/n; nb,psnr=rdo_page(p.read_bytes(),THR); t=p.with_suffix('.tmp'); t.write_bytes(nb); os.replace(t,p)
        rec['pages'][n].update(new=sha(p),new_bytes=len(nb),psnr=psnr); tot0+=rec['pages'][n]['bytes']; tot1+=len(nb); ps.append(psnr)
    rec['summary']={'frames':len(fr),'pages':len(pages),'page_bytes_before':tot0,'page_bytes_after':tot1,'psnr_min':min(ps),'psnr_mean':sum(ps)/len(ps)}
    RECEIPT.write_text(json.dumps(rec,indent=1)); print(json.dumps(rec['summary'],indent=1))
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'; rec=json.loads(RECEIPT.read_text())
    for n,h in rec['frames'].items(): shutil.copy2(BK/'frames'/n,AREA/n); assert sha(AREA/n)==h['orig'],n
    for n,h in rec['pages'].items(): shutil.copy2(BK/'pages'/n,OVR/n); assert sha(OVR/n)==h['orig'],n
    print('restored',len(rec['frames']),'frames +',len(rec['pages']),'pages, SHA verifies')
def status():
    if not RECEIPT.exists(): print('no receipt'); return
    rec=json.loads(RECEIPT.read_text())
    f=sum(sha(AREA/n)==v['new'] for n,v in rec['frames'].items()); p=sum(sha(OVR/n)==v['new'] for n,v in rec['pages'].items())
    print('frames test-state',f,'/',len(rec['frames']),'| pages test-state',p,'/',len(rec['pages'])); print(rec['summary'])
if __name__=='__main__': {'install':install,'restore':restore,'status':status}[sys.argv[1]]()
