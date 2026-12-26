"""pose.py <catalogue> <rapport...> : pose feuilles + BAM sur la copie d'essai R10 seulement ; catalogue en dernier. Les feuilles d'avant restent sur place."""
import sys,json,hashlib,shutil,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
H=Path(__file__).resolve().parent; G=Path('G:/AI/BG2_Upscale/backups/compat-tests/r3-mods/R10/game'); C=G/'iee-assets/creature-sprites'; sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest().upper()
assert not subprocess.run(['powershell.exe','-NoProfile','-Command',"Get-Process Baldur,BaldurReal,InfinityLoader -ErrorAction SilentlyContinue | % Path"],capture_output=True,text=True).stdout.strip(),'jeu ouvert'
rep={}; [rep.update(json.loads((H/p).read_text())) for p in sys.argv[2:]]
def f(v):
    d=C/v['registry']
    if not d.exists() or d.stat().st_size!=v['bytes']: shutil.copyfile(H/'shards'/v['registry'],d)
    assert sha(d)==v['sha256']
    if 'bam_sha256' in v: b=G/'override'/f"{v['resref']}.BAM"; shutil.copyfile(H/'bam'/b.name,b); assert sha(b)==v['bam_sha256'],b
with ThreadPoolExecutor(8) as p: list(p.map(f,rep.values()))
shutil.copyfile(sys.argv[1],C/'CreatureSprites-XN.catalog'); print('pose',len(rep),sha(C/'CreatureSprites-XN.catalog')[:8])
