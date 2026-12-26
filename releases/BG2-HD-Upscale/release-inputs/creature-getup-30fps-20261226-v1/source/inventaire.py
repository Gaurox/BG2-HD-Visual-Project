"""Toutes les feuilles du catalogue, par type d'animation : cycles de releve (NearInfinity) a corriger"""
import json,csv,re,collections,hashlib
from pathlib import Path
import run_creature_sprite_x2 as reg
H=Path(__file__).resolve().parent; CAT=Path('.work/toutes-armes-jeu-20261226-v1/shards/CreatureSprites-XN.catalog'); cat=reg.read_sealed_catalog_index(CAT,hashlib.sha256(CAT.read_bytes()).hexdigest().upper())
TY=('character','character_old','monster','monster_old','monster_icewind','monster_large','monster_large16','monster_layered','monster_layered_spell','monster_ankheg','monster_quadrant','monster_multi','multi_new','ambient','ambient_static','town_static','flying','effect')
ty={}; name={}
for r in csv.DictReader(open('sprite/index/sprite_animations.csv',encoding='utf-8')):
    k=next(x for x in r if x and 'animation_id' in x.lower()); a='0x%04X'%int(r[k],16); ty[a]=next((x for x in r.values() if x in TY),'?'); name[a]=list(r.values())[2]
S={}
for d in cat['directory']:
    s=cat['shards'][d['shard_index']]; S.setdefault((d['resref'],Path(s['registry']).name),dict(n=s['resource_count'],o=d['resource_ordinal'],an=[]))['an'].append(d['animation_id'])
out=[dict(resref=k[0],reg=k[1],**v,types=sorted({ty.get(a,'?') for a in v['an']})) for k,v in S.items()]; (H/'inventaire.json').write_text(json.dumps(out)); (H/'types.json').write_text(json.dumps(dict(ty=ty,name=name)))
print(len(out),'feuilles'); print(collections.Counter(ty.get(a,'?') for a in {a for v in S.values() for a in v['an']}))
for t in TY+('?',):
    L=[o for o in out if t in o['types']]
    if L: suf=collections.Counter(re.sub(r'^(WQ..?.|C...[1-6]|.{4})','',o['resref']) for o in L); print(t,len(L),'mixtes',sum(len(o['types'])>1 for o in L),suf.most_common(30) if t not in('character',) else len(suf))
