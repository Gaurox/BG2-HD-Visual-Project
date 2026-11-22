"""Reversible in-game test: AM3000A (AR3000) stored at x2 then re-enlarged to x4 (simulated, no engine change).
Install: backs up the 48 loose frames + AR3000.index, swaps frames, removes AR3000.index so the DLL falls back to loose files.
Restore: puts everything back and verifies SHA-256.  Usage: python am3000a_x2sim.py install|restore|status
"""
import hashlib,json,os,shutil,subprocess,sys
import numpy as np
from pathlib import Path
from PIL import Image
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts')
from workspace_paths import get_path
GAME=Path(get_path('bg2ee_game_root')); ASSETS=GAME/'iee-assets'
AREA=ASSETS/'areas'/'AR3000'; INDEX=ASSETS/'area-animation-pack'/'AR3000.index'
BK=GAME/'iee-qa-backups'/'optim-test-am3000a-x2sim-20261122-v1'
RECEIPT=BK/'receipt.json'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def frames(): return sorted(AREA.glob('AAX4-AM3000A-frame*.rgba'))
def closed():
    out=subprocess.run(['tasklist'],capture_output=True,text=True).stdout.lower()
    return not any(n in out for n in ('baldur','infinityloader'))
def sim(raw,w,h):
    a=np.frombuffer(raw,np.uint8).reshape(h,w,4)
    chans=[Image.fromarray(a[...,c]).resize((w//2,h//2),Image.BOX).resize((w,h),Image.BILINEAR) for c in range(4)]
    return np.stack([np.asarray(c) for c in chans],-1).astype(np.uint8).tobytes()
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'
    assert not BK.exists(),'sauvegarde deja presente'
    W,H=992,884; fs=frames(); assert len(fs)==48 and INDEX.exists()
    BK.mkdir(parents=True); (BK/'frames').mkdir()
    rec={'frames':{},'index_sha256':sha(INDEX)}
    for f in fs:
        shutil.copy2(f,BK/'frames'/f.name); rec['frames'][f.name]={'orig':sha(f)}
    shutil.copy2(INDEX,BK/INDEX.name)
    for f in fs:
        raw=f.read_bytes(); assert len(raw)==W*H*4
        new=sim(raw,W,H); tmp=f.with_suffix('.tmp'); tmp.write_bytes(new); os.replace(tmp,f)
        rec['frames'][f.name]['new']=sha(f)
    INDEX.unlink()
    RECEIPT.write_text(json.dumps(rec,indent=1))
    print('installed',len(fs),'frames; AR3000.index retire; backup',BK)
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'
    rec=json.loads(RECEIPT.read_text())
    for n,h in rec['frames'].items():
        shutil.copy2(BK/'frames'/n,AREA/n); assert sha(AREA/n)==h['orig'],n
    shutil.copy2(BK/'AR3000.index',INDEX); assert sha(INDEX)==rec['index_sha256']
    print('restored',len(rec['frames']),'frames + index, SHA verifies')
def status():
    rec=json.loads(RECEIPT.read_text()) if RECEIPT.exists() else None
    print('index present:',INDEX.exists(),'| receipt:',bool(rec))
    if rec:
        cur={n:sha(AREA/n) for n in rec['frames']}
        print('frames in x2sim state:',sum(cur[n]==v['new'] for n,v in rec['frames'].items()),'in original state:',sum(cur[n]==v['orig'] for n,v in rec['frames'].items()))
if __name__=='__main__': {'install':install,'restore':restore,'status':status}[sys.argv[1]]()
