"""Installe/restaure les pages RDO T=32 dans l'override du jeu (jeu et InfinityLoader fermes).
  python -B install.py install | restore | status
install : pour chaque destination override/*.PVRZ de content.json (kind=map) dont le fichier installe = page d'origine :
  1) sauvegarde de l'ORIGINAL (octets verifies) dans iee-qa-backups/optim-rdo-t32-all-maps-20261122-v1/  2) remplacement par la page T=32
  (fichier temporaire + os.replace par nom : un lien physique existant n'est jamais modifie en place).
  Les pages dont le registre Route 2 contrôle les octets sont exclues de l'installation.
  Destinations dont l'octet installe n'est ni l'original ni T=32 : ignorees et listees (derive).
"""
import hashlib,json,os,shutil,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent; ROOT=HERE.parents[2]; RUN=HERE/'run'
sys.path.insert(0,str(ROOT/'pipeline/scripts'))
sys.path.insert(0,str(ROOT/'engine/InfinityEngine-Enhancer/source-patchee/tools'))
from generate_water_route2_registry import default_input, load_registry, registered_pvrz
from workspace_paths import get_path
GAME=Path(get_path('bg2ee_game_root')); BK=GAME/'iee-qa-backups/optim-rdo-t32-all-maps-20261122-v1'; RECEIPT=BK/'receipt.json'
CONTENT=ROOT/'releases/BG2-HD-Upscale/manifests/content.json'
RESTORED=ROOT/'pipeline/recipes/map-original-sharing-20261121-v1/run/restored/override'
def sha(b): return hashlib.sha256(b).hexdigest().upper()
def shaf(p): return sha(Path(p).read_bytes())
def closed():
    out=subprocess.run(['tasklist'],capture_output=True,text=True).stdout.lower()
    return not any(n in out for n in ('baldur','infinityloader'))
def plan():
    ents=json.loads(CONTENT.read_bytes())['entries']; d={}
    _, registry = load_registry(default_input())
    protected = registered_pvrz(registry)
    for x in ents:
        destination = x['destination'].lower()
        if x['kind']=='map' and destination.endswith('.pvrz') and destination not in protected:
            src=(RESTORED/Path(x['destination']).name) if x['source'].lower().endswith('.zip') else (ROOT/x['source'])
            d[x['destination']]=(x['sha256'].upper(),src)
    return d
def atomic(path,data):
    t=path.with_name(path.name+'.t32tmp'); t.write_bytes(data); os.replace(t,path)
def install():
    assert closed(),'Quitter BG2EE et InfinityLoader'; assert not BK.exists(),'sauvegarde deja presente'
    free=shutil.disk_usage(GAME).free; assert free>25*2**30,f'espace libre insuffisant ({free/2**30:.0f} Go)'
    P=plan(); BK.mkdir(parents=True); rec={'files':{},'skipped':{}}; t0=time.time(); newsha={}
    for i,(dest,(osha,src)) in enumerate(sorted(P.items()),1):
        name=Path(dest).name; target=GAME/dest; newp=RUN/'pages'/f'{osha}.PVRZ'
        if osha not in newsha: newsha[osha]=shaf(newp)
        nsha=newsha[osha]
        cur=shaf(target) if target.exists() else None
        if cur==osha: ob=target.read_bytes()
        elif cur==nsha: ob=src.read_bytes()
        else: rec['skipped'][dest]={'installed':cur,'orig':osha,'new':nsha}; continue
        assert sha(ob)==osha,f'{name}: octets d origine invalides'
        (BK/name).write_bytes(ob); rec['files'][dest]={'orig':osha,'new':nsha,'was':'orig' if cur==osha else 'new'}
        if cur==osha and nsha!=osha: atomic(target,newp.read_bytes())
        if i%500==0: print(f'{i}/{len(P)} {time.time()-t0:.0f}s',flush=True)
    RECEIPT.write_text(json.dumps(rec,indent=0))
    print('installed',len(rec['files']),'destinations; ignorees (derive):',len(rec['skipped']),f'{time.time()-t0:.0f}s',flush=True)
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'; rec=json.loads(RECEIPT.read_text()); n=0
    for dest,h in rec['files'].items():
        target=GAME/dest; ob=(BK/Path(dest).name).read_bytes(); assert sha(ob)==h['orig'],dest
        if not target.exists() or shaf(target)!=h['orig']: atomic(target,ob); n+=1
    print('restored ORIGINAL:',len(rec['files']),'destinations verifiees,',n,'remplacees')
def status():
    rec=json.loads(RECEIPT.read_text()); c={'t32':0,'original':0,'autre':0}
    for dest,h in rec['files'].items():
        s=shaf(GAME/dest); c['t32' if s==h['new'] and h['new']!=h['orig'] else 'original' if s==h['orig'] else 'autre']+=1
    print(c,'ignorees:',len(rec['skipped']))
if __name__=='__main__': {'install':install,'restore':restore,'status':status}[sys.argv[1]]()
