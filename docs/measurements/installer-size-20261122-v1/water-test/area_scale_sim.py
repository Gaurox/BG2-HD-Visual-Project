"""Test reversible en jeu : TOUTES les animations d'une zone stockees a l'echelle x2 (ou x3) puis reagrandies a x4 (simulation, sans changement moteur).
Le DLL lit les frames loose de iee-assets/areas/<ZONE>/ quand <ZONE>.index est absent de area-animation-pack/.
Usage : python area_scale_sim.py <ZONE> <2|3> install|restore|status   (jeu et InfinityLoader fermes)"""
import hashlib,json,os,shutil,subprocess,sys,zipfile
import numpy as np
from pathlib import Path
from PIL import Image
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts')
from workspace_paths import get_path
GAME=Path(get_path('bg2ee_game_root')); ASSETS=GAME/'iee-assets'
PACK='G:/AI/BG2_Upscale/pipeline/recipes/area-animation-tiles-20261121-v1/run/area-animations-tiled-test.zip'
area,fac,action=sys.argv[1].upper(),int(sys.argv[2]),sys.argv[3]
AREA=ASSETS/'areas'/area; INDEX=ASSETS/'area-animation-pack'/f'{area}.index'
BK=GAME/f'iee-qa-backups/optim-test-{area.lower()}-x{fac}sim-20261122-v1'; RECEIPT=BK/'receipt.json'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def closed():
    out=subprocess.run(['tasklist'],capture_output=True,text=True).stdout.lower(); return not any(n in out for n in ('baldur','infinityloader'))
def sim(raw,w,h):
    a=np.frombuffer(raw,np.uint8).reshape(h,w,4); lw,lh=max(1,round(w*fac/4)),max(1,round(h*fac/4))
    ch=[Image.fromarray(a[...,c]).resize((lw,lh),Image.BOX).resize((w,h),Image.BILINEAR) for c in range(4)]
    return np.stack([np.asarray(c) for c in ch],-1).astype(np.uint8).tobytes()
def frames():
    j=json.loads(zipfile.ZipFile(PACK).read(f'iee-assets/areas/{area}/manifest.json'))
    return [(r['resref'],f['asset'],f['sha256'],*f['physical_size_x4']) for r in j['resources'] for f in r['frames']]
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'; assert not BK.exists(),'sauvegarde deja presente'; assert INDEX.exists()
    fs=frames(); seen={}; 
    for res,n,s,w,h in fs:
        assert sha(AREA/n)==s,f'{n}: frame loose differente du manifeste'
        seen[n]=(res,s,w,h)
    BK.mkdir(parents=True); (BK/'frames').mkdir(); rec={'scale':fac,'frames':{}}
    shutil.copy2(INDEX,BK/INDEX.name); rec['index_sha256']=sha(INDEX)
    for n,(res,s,w,h) in seen.items():
        shutil.copy2(AREA/n,BK/'frames'/n); raw=(AREA/n).read_bytes(); assert len(raw)==w*h*4
        t=(AREA/n).with_suffix('.tmp'); t.write_bytes(sim(raw,w,h)); os.replace(t,AREA/n); rec['frames'][n]={'res':res,'orig':s,'new':sha(AREA/n)}
    INDEX.unlink(); RECEIPT.write_text(json.dumps(rec,indent=0))
    print(f'installed {area} x{fac}sim:',len(seen),'frames,',len({v['res'] for v in rec['frames'].values()}),'ressources; index retire; backup',BK)
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'; rec=json.loads(RECEIPT.read_text())
    for n,v in rec['frames'].items(): shutil.copy2(BK/'frames'/n,AREA/n); assert sha(AREA/n)==v['orig'],n
    shutil.copy2(BK/INDEX.name,INDEX); assert sha(INDEX)==rec['index_sha256']; print('restored',len(rec['frames']),'frames + index, SHA verifies')
def status():
    rec=json.loads(RECEIPT.read_text()) if RECEIPT.exists() else None
    print('index present:',INDEX.exists())
    if rec: c={n:sha(AREA/n) for n in rec['frames']}; print('test state:',sum(c[n]==v['new'] for n,v in rec['frames'].items()),'original:',sum(c[n]==v['orig'] for n,v in rec['frames'].items()),'/',len(c))
{'install':install,'restore':restore,'status':status}[action]()
