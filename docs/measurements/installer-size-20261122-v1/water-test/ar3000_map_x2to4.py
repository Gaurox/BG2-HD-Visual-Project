"""AR3000 map pages stored at simulated x2 then re-enlarged to x4 (same file geometry, TIS unchanged).
Page: 2x area downscale (alpha-weighted) -> bicubic x2 enlarge (alpha-premultiplied) -> BC3 (bc3_refined).
Usage: python ar3000_map_x2to4.py build|install|restore|status  (install/restore: game and InfinityLoader closed)
"""
import hashlib,json,shutil,struct,subprocess,sys,zlib
import numpy as np
from pathlib import Path
from PIL import Image
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts'); sys.path.insert(0,'G:/AI/BG2_Upscale/docs/measurements/installer-size-20261122-v1/water-test')
from workspace_paths import get_path
from bc3_refined import encode_bc3
from mos_decode import decode_pvrz_page
from ar3000_x2_native import down2,source_pages,sha,closed,PVR_MAGIC
GAME=Path(get_path('bg2ee_game_root')); OVR=GAME/'override'
OUT=Path('G:/AI/BG2_Upscale/maps/AR3000/runs/x2-resampled-x4-test-20261122-v1')
BK=GAME/'iee-qa-backups/optim-test-ar3000-map-x2to4-20261122-v1'; RECEIPT=BK/'receipt.json'
def up2(a):
    h,w=a.shape[:2]; al=a[...,3:4].astype(np.float32)/255
    pm=np.concatenate([a[...,:3].astype(np.float32)*al,a[...,3:4].astype(np.float32)],-1)
    rs=lambda x:np.stack([np.asarray(Image.fromarray(x[...,c],'F').resize((w*2,h*2),Image.BICUBIC)) for c in range(4)],-1)
    P=rs(pm); S=rs(a.astype(np.float32)); A=np.clip(P[...,3:4],0,255)
    rgb=np.where(A>127.5,P[...,:3]/np.maximum(A/255,1e-6),S[...,:3])
    return np.rint(np.clip(np.concatenate([rgb,A],-1),0,255)).astype(np.uint8)
def build():
    OUT.mkdir(parents=True,exist_ok=True); ps=[]
    for p in source_pages():
        img=decode_pvrz_page(p.read_bytes()); w,h=img.size
        orig=np.asarray(img.convert('RGBA')); new=up2(down2(img))
        mse=((orig.astype(np.float32)-new)**2).mean(); ps.append(10*np.log10(255**2/mse))
        payload=encode_bc3(new); pvr=struct.pack('<13I',PVR_MAGIC,0,11,0,0,0,h,w,1,1,1,1,0)+payload
        (OUT/p.name).write_bytes(struct.pack('<I',len(pvr))+zlib.compress(pvr,9)); print(p.name,'PSNR vs x4 original %.1f dB'%ps[-1])
    print('PSNR min %.1f mean %.1f'%(min(ps),sum(ps)/len(ps)))
def names(): return [p.name for p in source_pages()]
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'; assert not BK.exists()
    src=Path(GAME/'iee-qa-backups/optim-test-ar3000-full-20261122-v1/pages')
    for n in names(): assert sha(OVR/n)==sha(src/n),f'{n} pas a l\'etat d\'origine'
    BK.mkdir(parents=True); rec={}
    for n in names(): shutil.copy2(OVR/n,BK/n); rec[n]={'orig':sha(OVR/n)}
    for n in names(): shutil.copy2(OUT/n,OVR/n); rec[n]['new']=sha(OVR/n)
    RECEIPT.write_text(json.dumps(rec,indent=1)); print('installed',len(rec),'pages; backup',BK)
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'; rec=json.loads(RECEIPT.read_text())
    for n,h in rec.items(): shutil.copy2(BK/n,OVR/n); assert sha(OVR/n)==h['orig'],n
    print('restored',len(rec),'pages, SHA verifies')
def status():
    rec=json.loads(RECEIPT.read_text()) if RECEIPT.exists() else {}
    print('test state:',sum(sha(OVR/n)==v['new'] for n,v in rec.items()),'/',len(rec),'| original:',sum(sha(OVR/n)==v['orig'] for n,v in rec.items()))
if __name__=='__main__': {'build':build,'install':install,'restore':restore,'status':status}[sys.argv[1]]()
