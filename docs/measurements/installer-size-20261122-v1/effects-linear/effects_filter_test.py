"""Test reversible : DLL candidat avec option EnableEffectTextureLinearFiltering (effets en LINEAR au lieu de NEAREST).
  python effects_filter_test.py install [true|false] | restore | status      (jeu et InfinityLoader fermes)
install : copie le DLL candidat (build-effects-linear-20261122-v1) et regle la cle INI ; les originaux DLL/INI sont dans
iee-qa-backups/optim-effects-linear-filter-20261122-v1/ (SHA dans SHA256.txt). restore : remet DLL et INI d'origine, SHA verifies."""
import hashlib,os,shutil,subprocess,sys,re
from pathlib import Path
sys.path.insert(0,'G:/AI/BG2_Upscale/pipeline/scripts')
from workspace_paths import get_path
GAME=Path(get_path('bg2ee_game_root')); BK=GAME/'iee-qa-backups/optim-effects-linear-filter-20261122-v1'
DLL=GAME/'InfinityEngine-Enhancer.dll'; INI=GAME/'InfinityEngine-Enhancer.ini'
CAND=Path('G:/AI/BG2_Upscale/engine/InfinityEngine-Enhancer/source-patchee/build-effects-linear-20261122-v1/Release/InfinityEngine-Enhancer.dll')
KEY='EnableEffectTextureLinearFiltering'
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def closed():
    out=subprocess.run(['tasklist'],capture_output=True,text=True).stdout.lower(); return not any(n in out for n in ('baldur','infinityloader'))
ORIG={'dll':'884199B0EB22E01EC58900C25C68A8D660B0E4DE5374540D5930F6F94CCC574E','ini':'56DF50CCB86866B1E990A9E3941F78622FCDBA8F409E31ED74B53631D6E6D661'}
def install(val='true'):
    assert closed(),'Quitter BG2EE et InfinityLoader'
    assert sha(BK/'InfinityEngine-Enhancer.dll')==ORIG['dll'] and sha(BK/'InfinityEngine-Enhancer.ini')==ORIG['ini'],'sauvegarde invalide'
    assert sha(DLL)==ORIG['dll'] and sha(INI)==ORIG['ini'],'DLL/INI courants differents de la sauvegarde (deja installe ?)'
    t=DLL.with_name(DLL.name+'.tmp'); shutil.copyfile(CAND,t); os.replace(t,DLL)
    lines=INI.read_text(encoding='utf-8').splitlines(keepends=True); out=[]; done=False
    for l in lines:
        out.append(l)
        if not done and re.match(r'\s*EnableEffectAnimationX4\s*=',l):
            out.append(f'{KEY} = {val}\n'); done=True
    assert done,'EnableEffectAnimationX4 introuvable dans l INI'
    INI.write_text(''.join(out),encoding='utf-8'); print('installe : DLL candidat',sha(DLL)[:12],'| INI',KEY,'=',val)
def restore():
    assert closed(),'Quitter BG2EE et InfinityLoader'
    for n,k in (('InfinityEngine-Enhancer.dll','dll'),('InfinityEngine-Enhancer.ini','ini')):
        t=GAME/(n+'.tmp'); shutil.copyfile(BK/n,t); os.replace(t,GAME/n); assert sha(GAME/n)==ORIG[k],n
    print('restaure DLL et INI d\'origine, SHA verifies')
def status():
    print('DLL',('origine' if sha(DLL)==ORIG['dll'] else 'candidat/autre'),'| INI',('origine' if sha(INI)==ORIG['ini'] else 'modifie'))
    for l in INI.read_text(encoding='utf-8').splitlines():
        if KEY in l: print(l)
if __name__=='__main__':
    a=sys.argv[1]
    install(sys.argv[2] if len(sys.argv)>2 else 'true') if a=='install' else {'restore':restore,'status':status}[a]()
