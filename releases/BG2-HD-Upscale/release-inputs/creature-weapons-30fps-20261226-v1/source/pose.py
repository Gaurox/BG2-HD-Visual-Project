"""pose.py install|restore : uniquement sur la copie d'essai R10"""
import sys,json,hashlib,shutil,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent; G=Path('G:/AI/BG2_Upscale/backups/compat-tests/r3-mods/R10/game'); C=G/'iee-assets/creature-sprites'; O=G/'override'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest().upper()
assert 'BG2_Upscale/backups/compat-tests' in G.as_posix() and not subprocess.run(['powershell.exe','-NoProfile','-Command',"Get-Process Baldur,BaldurReal,InfinityLoader -ErrorAction SilentlyContinue | % Path"],capture_output=True,text=True).stdout.strip(),'jeu ouvert'
rep=json.loads((H/'report.json').read_bytes()); cat=C/'CreatureSprites-XN.catalog'
if sys.argv[1]=='install':
    assert sha(cat)==sha(H/'CreatureSprites-XN.catalog.r10') or sha(cat)==sha(H/'shards/CreatureSprites-XN.catalog')
    for r,v in rep.items():
        d=O/f'{r}.BAM'; assert not d.exists() or sha(d)==v['bam_sha256']; shutil.copyfile(H/'bam'/d.name,d); assert sha(d)==v['bam_sha256']
        s=C/v['registry']; shutil.copyfile(H/'shards'/v['registry'],s); assert sha(s)==v['sha256']
    shutil.copyfile(H/'shards/CreatureSprites-XN.catalog',cat); print('pose',len(rep),sha(cat)[:8])
else:
    shutil.copyfile(H/'CreatureSprites-XN.catalog.r10',cat)
    for r,v in rep.items():
        for f in(O/f'{r}.BAM',C/v['registry']):
            if f.exists(): f.unlink()
    print('retour',sha(cat)[:8])
