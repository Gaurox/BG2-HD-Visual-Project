"""Armes WPM des modeles 0x6400/02/03/05/06 : reperees par le catalogue r10"""
import json,hashlib
from pathlib import Path
import run_creature_sprite_x2 as registry
H=Path(__file__).resolve().parent; W={'S0','S1','S3','SC','SS','DD','AX','MC','CL','WH','FL','MS','M2','F0','F1','F2','F3','FS','GS','HB','S2','SP','QS','Q2','Q3','Q4','BW','BS','CB','SL'}
def main():
    p=H/'CreatureSprites-XN.catalog.r10'; cat=registry.read_sealed_catalog_index(p,hashlib.sha256(p.read_bytes()).hexdigest().upper()); o={}
    for d in cat['directory']:
        r=d['resref']
        if r.startswith('WPM') and r[3:5] in W and r[5:] not in('INV','OIN'): s=cat['shards'][d['shard_index']]; assert s['resource_count']==1; o[r]=dict(sha256=s['sha256'],bytes=s['registry_bytes'],registry=Path(s['registry']).name,frames=s['frame_count'])
    (H/'wp.json').write_text(json.dumps(o)); print(len(o),'feuilles WPM')
if __name__=='__main__': main()
