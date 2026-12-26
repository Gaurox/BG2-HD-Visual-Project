"""lecture seule : feuilles du catalogue installe, par resref"""
import json,tempfile,functools
from pathlib import Path
import lames,natif,palette_compact_registry as compact,run_creature_sprite_x2 as reg,hashlib
H=Path(__file__).resolve().parent; CAT=Path('.work/toutes-armes-jeu-20261226-v1/shards/CreatureSprites-XN.catalog')
def index():
    f=H/'index.json'
    if not f.exists():
        c=reg.read_sealed_catalog_index(CAT,hashlib.sha256(CAT.read_bytes()).hexdigest().upper()); D={}
        for d in c['directory']: s=c['shards'][d['shard_index']]; D.setdefault(d['animation_id'],{})[d['resref']]=(Path(s['registry']).name,s['resource_count'],d['resource_ordinal'],s['frame_count'])
        f.write_text(json.dumps(D))
    return json.loads(f.read_text())
def load(name,k=0):
    with tempfile.TemporaryDirectory() as t: l=Path(t)/'x.registry'; l.write_bytes(compact.expand((lames.G/name).read_bytes())); return lames.registry.inspect(l,include_frames=True)['resources'][k]
if __name__=='__main__':
    D=index(); print(len(D)); 
    for a in('0x4000','0x4400','0x4410','0x4500','0x4600','0x4700','0x4710','0x4800','0x6110','0xC500'): print(a,{r:v[1:] for r,v in list(D.get(a,{}).items())[:14]} if len(D.get(a,{}))<40 else [r for r in D[a] if not r.startswith('W')][:30])
