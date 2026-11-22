"""AR3000 map at native x2 (not re-enlarged), derived from the installed x4 pages: 2x area downscale of each page.
Layout stays consistent: x4 cells 264px (256+2*4 pad) -> 132px (128+2*2 pad); TIS tile dimension 256 -> 128.
Usage: python ar3000_x2_native.py build|install|restore|status
 build   : writes TIS+PVRZ to maps/AR3000/runs/x2-native-from-x4-test-20261122-v1/ (offline)
 install : backs up override A3000*.PVRZ + AR3000.TIS, copies the x2 build (game closed; other test states must be restored first)
"""
import hashlib,io,json,shutil,struct,subprocess,sys,zlib
import numpy as np
from pathlib import Path
from PIL import Image
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts')
from workspace_paths import get_path
from bc3_refined import encode_bc3
from mos_decode import decode_pvrz_page
GAME=Path(get_path('bg2ee_game_root')); OVR=GAME/'override'
SRC_BK=GAME/'iee-qa-backups/optim-test-ar3000-full-20261122-v1/pages'   # original x4 pages (SHA-verified by that receipt)
OUT=Path('G:/AI/BG2_Upscale/maps/AR3000/runs/x2-native-from-x4-test-20261122-v1')
BK=GAME/'iee-qa-backups/optim-test-ar3000-x2native-20261122-v1'; RECEIPT=BK/'receipt.json'
PVR_MAGIC=0x03525650
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def closed():
    out=subprocess.run(['tasklist'],capture_output=True,text=True).stdout.lower()
    return not any(n in out for n in ('baldur','infinityloader'))
def down2(img):
    a=np.asarray(img.convert('RGBA')).astype(np.float32); h,w=a.shape[:2]
    al=a[...,3:4]/255.0; pm=np.concatenate([a[...,:3]*al,a[...,3:4]],-1)
    f=lambda x:x.reshape(h//2,2,w//2,2,4).mean((1,3))
    P=f(pm); S=f(a); A=P[...,3:4]
    rgb=np.where(A>0.5,P[...,:3]/np.maximum(A/255.0,1e-6),S[...,:3])
    out=np.concatenate([np.clip(rgb,0,255),np.clip(A,0,255)],-1)
    return np.rint(out).astype(np.uint8)
def source_pages():
    return sorted(p for p in SRC_BK.glob('A3000*.PVRZ'))
def build():
    OUT.mkdir(parents=True,exist_ok=True)
    tis=bytearray((SRC_BK.parent.parent/'optim-test-ar3000-x2native-src'/'AR3000.TIS').read_bytes()) if False else bytearray((OVR/'AR3000.TIS').read_bytes())
    assert tis[:8]==b'TIS V1  '
    count,esz,hsz,tile=struct.unpack_from('<IIII',tis,8); assert esz==12 and hsz==24 and tile==256,(esz,hsz,tile)
    new=bytearray(tis[:8]+struct.pack('<IIII',count,12,24,tile//2))
    for i in range(count):
        page,u,v=struct.unpack_from('<3I',tis,24+12*i)
        if page==0xFFFFFFFF: new+=struct.pack('<3I',page,u,v)
        else:
            assert u%2==0 and v%2==0
            new+=struct.pack('<3I',page,u//2,v//2)
    (OUT/'AR3000.TIS').write_bytes(bytes(new))
    tot0=tot1=0
    for p in source_pages():
        b=p.read_bytes(); img=decode_pvrz_page(b); w,h=img.size
        arr=down2(img); payload=encode_bc3(arr)
        header=struct.pack('<13I',PVR_MAGIC,0,11,0,0,0,h//2,w//2,1,1,1,1,0)
        pvr=header+payload; blob=struct.pack('<I',len(pvr))+zlib.compress(pvr,9)
        (OUT/p.name).write_bytes(blob); tot0+=len(b); tot1+=len(blob)
        print(p.name,f'{w}x{h} -> {w//2}x{h//2}',len(b),'->',len(blob))
    print('TOTAL pages x4',tot0,'-> x2',tot1,'(%.1f%%)'%(100*tot1/tot0))
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'; assert not BK.exists()
    names=[p.name for p in source_pages()]+['AR3000.TIS']
    for n in names:   # states must be originals (other tests restored)
        ref=(SRC_BK/n) if n!='AR3000.TIS' else None
        if ref: assert sha(OVR/n)==sha(ref),f'{n}: restaurer ar3000_full_test.py avant'
    BK.mkdir(parents=True); rec={}
    for n in names:
        shutil.copy2(OVR/n,BK/n); rec[n]={'orig':sha(OVR/n)}
    for n in names:
        shutil.copy2(OUT/n,OVR/n); rec[n]['new']=sha(OVR/n)
    RECEIPT.write_text(json.dumps(rec,indent=1)); print('installed',len(names),'files; backup',BK)
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'; rec=json.loads(RECEIPT.read_text())
    for n,h in rec.items(): shutil.copy2(BK/n,OVR/n); assert sha(OVR/n)==h['orig'],n
    print('restored',len(rec),'files, SHA verifies')
def status():
    rec=json.loads(RECEIPT.read_text()) if RECEIPT.exists() else {}
    print('x2 installed:',sum(sha(OVR/n)==v['new'] for n,v in rec.items()),'/',len(rec),'| original:',sum(sha(OVR/n)==v['orig'] for n,v in rec.items()))
if __name__=='__main__': {'build':build,'install':install,'restore':restore,'status':status}[sys.argv[1]]()
