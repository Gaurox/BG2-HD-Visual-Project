"""Installe en jeu le traitement x2 simule (reduction BOX x2 puis agrandissement bilineaire a x4, meme taille de fichier) sur TOUTES les animations de zones.
Sauvegarde les frames loose + les index d'archive dans iee-qa-backups/optim-all-zones-x2sim-20261122-v1/ ; retire <ZONE>.index (repli loose du DLL).
  python all_zones_x2sim.py install | restore | status        (jeu et InfinityLoader fermes ; zones d'essai individuelles restaurees d'abord)"""
import hashlib,json,os,shutil,subprocess,sys,time,zipfile
from multiprocessing import Pool
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts')
from workspace_paths import get_path
GAME=Path(get_path('bg2ee_game_root')); ASSETS=GAME/'iee-assets'; AREAS=ASSETS/'areas'; IDX=ASSETS/'area-animation-pack'
BK=GAME/'iee-qa-backups/optim-all-zones-x2sim-20261122-v1'; RECEIPT=BK/'receipt.json'; TMP=BK/'_sim'
PACK='G:/AI/BG2_Upscale/pipeline/recipes/area-animation-tiles-20261121-v1/run/area-animations-tiled-test.zip'
def shaf(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def closed():
    out=subprocess.run(['tasklist'],capture_output=True,text=True).stdout.lower(); return not any(n in out for n in ('baldur','infinityloader'))
def sim(raw,w,h):
    a=np.frombuffer(raw,np.uint8).reshape(h,w,4); lw,lh=max(1,round(w*2/4)),max(1,round(h*2/4))
    ch=[Image.fromarray(a[...,c]).resize((lw,lh),Image.BOX).resize((w,h),Image.BILINEAR) for c in range(4)]
    return np.stack([np.asarray(c) for c in ch],-1).astype(np.uint8).tobytes()
def w_sim(job):
    sha,path,w,h=job; raw=Path(path).read_bytes(); assert hashlib.sha256(raw).hexdigest()==sha and len(raw)==w*h*4
    (TMP/f'{sha}.rgba').write_bytes(sim(raw,w,h)); return sha
def w_hash(p): return p,shaf(p)
def manifest():
    z=zipfile.ZipFile(PACK); out={}
    for m in sorted(i.filename for i in z.infolist() if i.filename.endswith('/manifest.json')):
        j=json.loads(z.read(m)); zone=j['area_id']; fr={}
        for r in j['resources']:
            for f in r['frames']: fr[f['asset']]=(f['sha256'],*f['physical_size_x4'])
        out[zone]=fr
    return out
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'; assert not BK.exists(),'sauvegarde deja presente'
    free=shutil.disk_usage(GAME).free; assert free>30*2**30,'espace insuffisant'
    M=manifest(); t0=time.time(); print('zones',len(M),'frames',sum(len(v) for v in M.values()),flush=True)
    paths=[]; 
    for z,fr in M.items():
        assert (IDX/f'{z}.index').exists() and (AREAS/z).is_dir(),f'{z}: index ou dossier absent'
        paths+= [str(AREAS/z/n) for n in fr]
    with Pool(14) as P: hs=dict(P.map(w_hash,paths,chunksize=64))
    bad=[p for z,fr in M.items() for n,(s,w,h) in fr.items() if hs[str(AREAS/z/n)]!=s for p in [str(AREAS/z/n)]]
    assert not bad,f'frames loose differentes du manifeste: {len(bad)} (ex. {bad[:3]}) : restaurer les essais individuels'
    print('preflight OK',f'{time.time()-t0:.0f}s',flush=True)
    BK.mkdir(parents=True); (BK/'frames').mkdir(); (BK/'index').mkdir(); TMP.mkdir()
    rec={'zones':{z:{'frames':{n:{'orig':s} for n,(s,w,h) in fr.items()},'index':shaf(IDX/f'{z}.index')} for z,fr in M.items()},'state':'backing-up'}
    for z,fr in M.items():
        (BK/'frames'/z).mkdir(); shutil.copy2(IDX/f'{z}.index',BK/'index'/f'{z}.index')
        for n in fr: shutil.copy2(AREAS/z/n,BK/'frames'/z/n)
    rec['state']='backed-up'; RECEIPT.write_text(json.dumps(rec)); print('sauvegarde OK',f'{time.time()-t0:.0f}s',flush=True)
    uniq={}
    for z,fr in M.items():
        for n,(s,w,h) in fr.items(): uniq.setdefault(s,(str(AREAS/z/n),w,h))
    jobs=[(s,p,w,h) for s,(p,w,h) in uniq.items()]
    with Pool(14) as P:
        for i,_ in enumerate(P.imap_unordered(w_sim,jobs,chunksize=4),1):
            if i%1000==0: print('sim',i,len(jobs),f'{time.time()-t0:.0f}s',flush=True)
    print('simulation OK',f'{time.time()-t0:.0f}s',flush=True)
    for z,fr in M.items():
        for n,(s,w,h) in fr.items():
            src=TMP/f'{s}.rgba'; t=(AREAS/z/n).with_suffix('.tmp'); shutil.copyfile(src,t); os.replace(t,AREAS/z/n)
            rec['zones'][z]['frames'][n]['new']=shaf(AREAS/z/n)
        (IDX/f'{z}.index').unlink()
    rec['state']='installed'; RECEIPT.write_text(json.dumps(rec)); shutil.rmtree(TMP)
    print('INSTALLE',len(M),'zones',f'{time.time()-t0:.0f}s',flush=True)
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'; rec=json.loads(RECEIPT.read_text()); n=0
    for z,v in rec['zones'].items():
        for name,h in v['frames'].items():
            tgt=AREAS/z/name
            if not tgt.exists() or shaf(tgt)!=h['orig']: shutil.copy2(BK/'frames'/z/name,tgt); n+=1; assert shaf(tgt)==h['orig'],name
        ip=IDX/f'{z}.index'
        if not ip.exists(): shutil.copy2(BK/'index'/f'{z}.index',ip)
        assert shaf(ip)==v['index'],z
    print('restaure ORIGINAL:',len(rec['zones']),'zones,',n,'frames remplacees, index remis')
def status():
    rec=json.loads(RECEIPT.read_text()); t=o=0; idx=0
    for z,v in rec['zones'].items():
        idx+=(IDX/f'{z}.index').exists()
        for name,h in v['frames'].items():
            s=shaf(AREAS/z/name); t+= s==h.get('new'); o+= s==h['orig']
    print('etat',rec['state'],'| frames test:',t,'original:',o,'| index presents:',idx,'/',len(rec['zones']))
if __name__=='__main__': {'install':install,'restore':restore,'status':status}[sys.argv[1]]()
