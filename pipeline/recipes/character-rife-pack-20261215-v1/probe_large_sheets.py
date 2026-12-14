"""Probe-only catalog: installed catalog with one route per given resref moved to its pack sheet (no install)."""
import json, shutil, sys
from pathlib import Path
sys.path.insert(0, "pipeline/scripts")
import run_creature_sprite_x2 as reg
from workspace_paths import get_path
RUN = Path(".work/character-rife-pack-20261215-v1")
OUT = RUN / "probe-wqlfsog1"
refs = sys.argv[1:]
game = Path(get_path("bg2ee_game_root", required=True))
src = game / "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
parent = reg.read_sealed_catalog_index(src, "1A4D001D4B363AF5C9A9FC5EC33A726E6192CA07EF3C948696857F38FC20ED4E")
components, shards = parent["components"].copy(), parent["shards"].copy()
animations = [dict(a) for a in parent["animations"]]
by_id = {a["animation_id"]: a for a in animations}
directory = list(parent["directory"])
if OUT.exists(): shutil.rmtree(OUT)
OUT.mkdir()
oracle = []
for ref in refs:
    row = json.loads((RUN / "per-ref" / f"{ref}.json").read_bytes()); out = row["output"]
    index, cidx = len(shards), len(components)
    shard = dict(index=index, registry="iee-assets/creature-sprites/" + out["registry"], sha256=out["sha256"],
                 crc32=out["crc32"], resource_count=1, frame_count=out["frames"], index_bytes=out["index_bytes"],
                 registry_bytes=out["bytes"])
    components.append(dict(index=cidx, digest=reg.catalog_component_digest(2, [reg.catalog_shard_entry_bytes(shard, None)]),
                           shard_start=index, shard_count=1, resource_count=1, frame_count=shard["frame_count"],
                           index_bytes=shard["index_bytes"], registry_bytes=shard["registry_bytes"]))
    shards.append(shard)
    shutil.copyfile(RUN / "shards" / out["registry"], OUT / out["registry"])
    lines = (RUN / "per-ref" / f"{ref}.oracle").read_text().splitlines()
    moved = False
    for k, r in enumerate(directory):
        if r["resref"] != ref or moved: continue
        moved = True  # one model per resref: the native component stays used by the other models
        old = r["component_index"]
        directory[k] = dict(r, component_index=cidx, shard_index=index, resource_ordinal=0)
        a = by_id[r["animation_id"]]
        used = {d["component_index"] for d in directory if d["animation_id"] == a["animation_id"]}
        a["component_indices"] = sorted((set(a["component_indices"]) | {cidx}) - ({old} - used))
        model = r["animation_id"].removeprefix("0x")
        oracle += [model + line[line.index(" "):] for line in lines]
    print(ref, "route déplacée:", r_moved if (r_moved:=next(d["animation_id"] for d in directory if d["resref"]==ref and d["component_index"]==cidx)) else None, "index Mio:", round(out["index_bytes"] / 2**20, 1))
info = reg.write_registry_catalog_index(OUT / src.name, 2, animations, components, shards, directory,
                                        [c["digest"] for c in components], {})
reg.read_sealed_catalog_index(OUT / src.name, info["sha256"])
(OUT / "oracle.txt").write_text("\n".join(oracle) + "\n", encoding="ascii")
print("catalogue", info["sha256"][:16], "lignes oracle", len(oracle))
