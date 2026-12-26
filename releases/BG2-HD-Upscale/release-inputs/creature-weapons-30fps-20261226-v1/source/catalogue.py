"""Catalogue candidat = catalogue r10 de la copie d'essai, 144 feuilles repointees. Rien n'est installe."""
import json,hashlib
from pathlib import Path
import run_creature_sprite_x2 as registry
H=Path(__file__).resolve().parent; G=Path('G:/AI/BG2_Upscale/backups/compat-tests/r3-mods/R10/game/iee-assets/creature-sprites')
base=G/'CreatureSprites-XN.catalog'; keep=H/'CreatureSprites-XN.catalog.r10'
if not keep.exists(): keep.write_bytes(base.read_bytes())
sha=hashlib.sha256(keep.read_bytes()).hexdigest().upper(); assert sha.startswith('C2A3F944'); cat=registry.read_sealed_catalog_index(keep,sha); rep=json.loads((H/'report.json').read_bytes())
new={}; 
for r,v in rep.items(): new.setdefault(v['old_sheet'],(r,v))
assert len(new)==len(rep),'feuilles partagees'
shards=[dict(s) for s in cat['shards']]; hit=0
for s in shards:
    o=new.get(s['sha256'])
    if o: o=o[1]; hit+=1; s.update(sha256=o['sha256'],crc32=o['crc32'],frame_count=o['frames'],index_bytes=o['index_bytes'],registry_bytes=o['bytes'],registry='iee-assets/creature-sprites/'+o['registry'])
assert hit==len(rep),hit
comps=[dict(c) for c in cat['components']]
for c in comps:
    part=shards[c['shard_start']:c['shard_start']+c['shard_count']]; c['digest']=registry.catalog_component_digest(cat['scale'],[registry.catalog_shard_entry_bytes(s,None) for s in part])
    for k in('frame_count','index_bytes','registry_bytes'): c[k]=sum(int(s[k]) for s in part)
r=registry.write_registry_catalog_index(H/'shards'/'CreatureSprites-XN.catalog',cat['scale'],cat['animations'],comps,shards,cat['directory'],[c['digest'] for c in comps],{})
registry.read_sealed_catalog_index(H/'shards'/'CreatureSprites-XN.catalog',r['sha256'])
M={'S':'5002','M':'6311','N':'6110','L':'6100'}; have={(d['animation_id'],d['resref']) for d in cat['directory']}; assert all((f'0x{M[x[2]]}',x) in have for x in rep)
(H/'probe-oracle.txt').write_text(''.join(l.replace('@',M[l[4]],1)+'\n' for l in (H/'oracle.txt').read_text().splitlines()),encoding='ascii',newline='\n')
print('base',sha[:8],'candidat',r['sha256'],'feuilles',hit,'modeles',len({d['animation_id'] for d in cat['directory'] if d['resref'] in rep}))
