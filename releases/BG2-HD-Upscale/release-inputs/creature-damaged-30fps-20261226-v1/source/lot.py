"""lot.py <v> <dossier> <slug> <catalogue> <rapport> <json qa/notes> : candidat de release, inventaire, entrees (liens durs, meme volume)"""
import sys,json,hashlib,os
from pathlib import Path
R=Path('G:/AI/BG2_Upscale/releases/BG2-HD-Upscale'); H=Path(__file__).resolve().parent; v,dos,slug,catp,rp,extra=sys.argv[1:]; sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
rep=json.loads((H/rp).read_text()); D=R/'release-inputs'/dos; (D/'creature-sprites').mkdir(parents=True); (D/'override').mkdir(); prev=json.loads((R/f'manifests/creature-sprites-30fps-release-candidate-v{int(v)-1}.json').read_text(encoding='utf-8'))
def link(a,b): b.exists() or os.link(a,b)   # BAM commun a deux feuilles
rows=[]
for old,o in sorted(rep.items(),key=lambda x:(x[1]['resref'],x[0])):
    link(H/'shards'/o['registry'],D/'creature-sprites'/o['registry']); r=dict(resref=o['resref'],animation=o['anim'],registry=o['registry'],registry_sha256=o['sha256'],registry_bytes=o['bytes'],replaces=old)
    if 'bam_sha256' in o: link(H/'bam'/f"{o['resref']}.BAM",D/'override'/f"{o['resref']}.BAM"); r.update(bam_sha256=o['bam_sha256'],bam_bytes=o['bam_bytes'])
    rows.append(r)
c=D/'creature-sprites/CreatureSprites-XN.catalog'; c.write_bytes(Path(catp).read_bytes()); s=sha(c); inv=f'sprite-inventories/{slug}-{s[:16]}.json'
(R/'manifests'/inv).write_text(json.dumps(dict(schema='creature-corrections-30fps-release-inventory-v1',catalog_sha256=s,resources=rows),indent=1)+'\n',encoding='utf-8',newline='\n')
b=[r for r in rows if 'bam_sha256' in r]; e=json.loads(Path(extra).read_text(encoding='utf-8'))
m=dict(schema=f'creature-sprites-30fps-release-candidate-v{v}',created='2026-12-26',status=e['status'],component_id=4200,component_label='sprites-approved-creatures-x2',payload_group='sprites-approved-creatures-x2',base=f'creature-sprites-30fps-release-candidate-v{int(v)-1}.json',
 catalog=dict(file='CreatureSprites-XN.catalog',sha256=s,bytes=c.stat().st_size,replaces_sha256=prev['catalog']['sha256'],destination_root='iee-assets/creature-sprites'),
 delta=dict(registries_replaced=len(rows),registry_bytes=sum(r['registry_bytes'] for r in rows),registry_bytes_before=sum(o['old_bytes'] for o in rep.values() if 'old_bytes' in o) if all('old_bytes' in o for o in rep.values()) else None,widened_bams=len(b),override_bam_bytes=sum(r['bam_bytes'] for r in b),by_kind=e['by_kind']),
 inventory=inv,source_folder=f'releases/BG2-HD-Upscale/release-inputs/{dos}',renderer=prev['renderer'],qa=e['qa'],integration_notes=e['notes'],test_fixtures_not_to_ship=['M_QATTA.lua'])
(R/f'manifests/creature-sprites-30fps-release-candidate-v{v}.json').write_text(json.dumps(m,indent=2,ensure_ascii=False)+'\n',encoding='utf-8',newline='\n'); print(len(rows),'feuilles',len(b),'BAM',s[:8],inv)
