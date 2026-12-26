"""catalogue.py <base.catalog> <sortie> <oracle sortie> <rapport...> : repointe chaque feuille remplacee (rapport {ancien fichier: feuille}). Rien n'est installe."""
import json,hashlib,sys
from pathlib import Path
import run_creature_sprite_x2 as registry
H=Path(__file__).resolve().parent; base=Path(sys.argv[1]); cat=registry.read_sealed_catalog_index(base,hashlib.sha256(base.read_bytes()).hexdigest().upper()); rep={}
for p in sys.argv[4:]: rep.update(json.loads((H/p).read_text()))
use={}; [use.setdefault(d['shard_index'],set()).add(d['resref']) for d in cat['directory']]; idx={Path(s['registry']).name:i for i,s in enumerate(cat['shards'])}; assert len(idx)==len(cat['shards'])
shards=[dict(s) for s in cat['shards']]
for old,o in rep.items():
    k=idx[old]; assert use[k]=={o['resref']},(old,use[k]); s=shards[k]; s.update(sha256=o['sha256'],crc32=o['crc32'],frame_count=o['frames'],index_bytes=o['index_bytes'],registry_bytes=o['bytes'],registry='iee-assets/creature-sprites/'+o['registry'])
comps=[dict(c) for c in cat['components']]
for c in comps:
    part=shards[c['shard_start']:c['shard_start']+c['shard_count']]; c['digest']=registry.catalog_component_digest(cat['scale'],[registry.catalog_shard_entry_bytes(s,None) for s in part])
    for k in('frame_count','index_bytes','registry_bytes'): c[k]=sum(int(s[k]) for s in part)
out=Path(sys.argv[2]); r=registry.write_registry_catalog_index(out,cat['scale'],cat['animations'],comps,shards,cat['directory'],[c['digest'] for c in comps],{}); registry.read_sealed_catalog_index(out,r['sha256'])
n=[s['registry'] for s in shards]; print('catalogue',r['sha256'],len(rep),'feuilles remplacees ; noms uniques',len(set(n)),'/',len(n),'; octets',sum(o['bytes'] for o in rep.values()),'routes',sum(len([d for d in cat['directory'] if d['shard_index']==idx[k]]) for k in list(rep)[:0]))
