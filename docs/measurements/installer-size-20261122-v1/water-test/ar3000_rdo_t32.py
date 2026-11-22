"""AR3000: RDO-lite T=32 with 10 neighbour candidates on the 42 map pages (derived from the ORIGINAL pages). Usage: install|restore|status (game closed)."""
import json,shutil,struct,sys,zlib
import numpy as np
from pathlib import Path
sys.path.insert(0,'G:/AI/BG2_Upscale/docs/measurements/installer-size-20261122-v1/water-test'); sys.path.insert(0,'G:/AI/BG2_Upscale/docs/measurements/installer-size-20261122-v1')
from ar3000_full_test import sha,closed,OVR,GAME
from rdo_lite import dec_color,dec_alpha
T=32.0
BK=GAME/'iee-qa-backups/optim-test-ar3000-rdo-t32-20261122-v1'; RECEIPT=BK/'receipt.json'
ORIG=GAME/'iee-qa-backups/optim-test-ar3000-full-20261122-v1/pages'
PAGES=[f'A3000{i:02d}.PVRZ' for i in range(42)]
def rdo10(b,T):
    raw=zlib.decompress(b[4:]); assert struct.unpack_from('<I',b,0)[0]==len(raw)
    pf=struct.unpack_from('<Q',raw,8)[0]; h,w=struct.unpack_from('<II',raw,24); meta=struct.unpack_from('<I',raw,48)[0]
    off=52+meta; body=raw[off:]; bs=8 if pf==7 else 16; nb=len(body)//bs
    blk=np.frombuffer(body[:nb*bs],np.uint8).reshape(nb,bs).copy()
    dec=lambda x: dec_color(x[:,bs-8:]) if bs==8 else np.concatenate([dec_color(x[:,8:]),dec_alpha(x[:,:8])],2)
    D=dec(blk); cur=blk.copy(); curD=D.copy(); wb=w//4
    for o in (1,wb,2,wb+1,3,4,wb-1,2*wb,wb+2,wb*3):
        idx=np.arange(o,nb); cand=cur[idx-o]; candD=curD[idx-o]
        e=((candD-D[idx])**2).mean((1,2)); ok=(e<=T)&(~(cur[idx]==cand).all(1)); sel=idx[ok]; cur[sel]=cand[ok]; curD[sel]=candD[ok]
    mse=((curD-D)**2).mean(); ps=float(10*np.log10(255**2/mse)) if mse>0 else 99.0
    new=raw[:off]+cur.tobytes()+body[nb*bs:]
    return struct.pack('<I',len(new))+zlib.compress(new,9),ps
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'; assert not BK.exists()
    BK.mkdir(parents=True); rec={'threshold':T,'candidates':10,'pages':{}}; t0=t1=0; pss=[]
    for n in PAGES: shutil.copy2(ORIG/n,BK/n)
    for n in PAGES:
        b=(ORIG/n).read_bytes(); nb,ps=rdo10(b,T); (OVR/n).write_bytes(nb)
        rec['pages'][n]={'orig':sha(ORIG/n),'new':sha(OVR/n),'psnr':ps}; t0+=len(b); t1+=len(nb); pss.append(ps)
    rec['bytes']=[t0,t1]; rec['psnr_min']=min(pss); rec['psnr_mean']=sum(pss)/len(pss)
    RECEIPT.write_text(json.dumps(rec,indent=1)); print('installed',len(PAGES),'pages',t0,'->',t1,'(%.1f%%)'%(100*t1/t0),'PSNR min %.1f mean %.1f'%(rec['psnr_min'],rec['psnr_mean']))
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'; rec=json.loads(RECEIPT.read_text())
    for n,h in rec['pages'].items(): shutil.copy2(BK/n,OVR/n); assert sha(OVR/n)==h['orig'],n
    print('restored ORIGINAL',len(rec['pages']),'pages, SHA verifies')
def status():
    rec=json.loads(RECEIPT.read_text()) if RECEIPT.exists() else {'pages':{}}
    print('t64 state:',sum(sha(OVR/n)==v['new'] for n,v in rec['pages'].items()),'/',len(rec['pages']),'| original:',sum(sha(OVR/n)==v['orig'] for n,v in rec['pages'].items()))
if __name__=='__main__': {'install':install,'restore':restore,'status':status}[sys.argv[1]]()
