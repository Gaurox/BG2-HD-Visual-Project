"""sans5.py : copie d'essai remise a l'etat du lot 1 (catalogue du releve, BAM du lot 2 retires s'ils viennent de nous)"""
import json,hashlib,shutil
from pathlib import Path
H=Path(__file__).resolve().parent; G=Path('G:/AI/BG2_Upscale/backups/compat-tests/r3-mods/R10/game'); S=Path("G:/SteamLibrary/steamapps/common/Baldur's Gate II Enhanced Edition/override"); sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest().upper()
B={v['resref']:v['bam_sha256'] for v in json.loads((H/'report-abime.json').read_text()).values() if 'bam_sha256' in v}; steam=[r for r in B if (S/f'{r}.BAM').exists()]; print('BAM presents aussi dans la r10 :',len(steam),steam[:5]); assert not steam
n=0
for r,h in B.items():
    p=G/'override'/f'{r}.BAM'
    if p.exists(): assert sha(p)==h,p; p.unlink(); n+=1
shutil.copyfile(H/'releve.catalog',G/'iee-assets/creature-sprites/CreatureSprites-XN.catalog'); print('retires',n)
