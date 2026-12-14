"""Verify the Character run and build a catalog with private 0x6110 routes."""
import collections
import hashlib
import json
import shutil
import struct
import time
from pathlib import Path

import palette_compact_registry as compact
import palette_registry as v6
import run_creature_sprite_x2 as reg
from palette_q3m_partners import PROFILE_BYTES


WORK=Path(".work")
ROOT=WORK/"character-rife-6110-complet-20261214-v1"
PLAN=ROOT/"target-plan.json"
ACTIVE=WORK/"chfb1g11-rife-6110-steam-dev-20261214-v1/report.json"
WALK=WORK/"chfb1g11-rife-6110-20261214-v1/candidate-rife"
AUTH=Path("output/characters-xbr-gpu-q3m-cpu-20261207-v1/candidat.json")
SCOPE=Path("sprite/families/playable-characters/6110-human-female-fighter/research/palette-q3m-p3-20261001-v3-full-6110/scope.json")
TARGET,WALK_REF="0x6110","CHFB1G11"


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def verify_leaf(old,new,row):
    assert sha(new)==row["output"]["sha256"]
    old_meta,old_planes=compact.expand_metadata(old.read_bytes())
    new_meta,new_planes=compact.expand_metadata(new.read_bytes())
    frames,cycles=struct.unpack_from("<II",old_meta,72)
    nf,nc=struct.unpack_from("<II",new_meta,72)
    assert nc==2*cycles+1
    assert frames==row["native_frames"] and nf==row["output"]["frames"]==frames+row["frames_added"]
    assert struct.unpack_from("<8s6I",new_meta)==(reg.XN_REGISTRY_MAGIC,7,2,1,0xffff,9,3)
    assert old_meta[32:72]==new_meta[32:72]
    off=80+PROFILE_BYTES
    assert old_meta[80:80+frames*v6.FRAME_BYTES]==new_meta[off:off+frames*v6.FRAME_BYTES]
    assert new_planes.startswith(old_planes)
    native_cycles=old_meta[80+frames*v6.FRAME_BYTES:]
    native_cycle_count=0
    native_pos=0
    native_sizes=[]
    while native_pos<len(native_cycles):
        size,=struct.unpack_from("<I",native_cycles,native_pos)
        native_sizes.append(size)
        native_pos+=4+4*size
        native_cycle_count+=1
    assert native_cycle_count==cycles
    pos=off+nf*v6.FRAME_BYTES
    assert new_meta[pos:pos+len(native_cycles)]==native_cycles
    pos+=len(native_cycles)
    filled=0
    seen=set()
    for expected in native_sizes:
        n,=struct.unpack_from("<I",new_meta,pos)
        assert n==expected
        cells=struct.unpack_from(f"<{n}I",new_meta,pos+4)
        assert all(m==65535 or frames<=m<nf for m in cells)
        filled+=sum(m!=65535 for m in cells)
        seen.update(m for m in cells if m!=65535)
        pos+=4+4*n
    assert filled==row["interpolated_slots"] and len(seen)==row["frames_added"]
    assert struct.unpack_from("<4I",new_meta,pos)==(3,65535,0xf30f,cycles) and pos+16==len(new_meta)


def main():
    started=time.perf_counter()
    source=load(AUTH)["resources"]
    plan=load(PLAN)
    active=load(ACTIVE)
    catalog=Path(active["parent_catalog"])
    parent=reg.read_sealed_catalog_index(catalog,active["catalog_sha256"])
    receipt=load(WORK/"chfb1g11-rife-6110-steam-dev-20261214-v1"/"installation.json")
    assert receipt["installed_catalog_sha256"]==active["catalog_sha256"]
    walk_proof=load(WALK/"report.json")
    rows={p.stem:load(p) for p in (ROOT/"per-shard").glob("*.json")}
    assert set(rows)==set(plan)-{WALK_REF},set(plan)-set(rows)
    old_routes={(r["animation_id"],r["resref"]):r for r in parent["directory"]}
    walk=old_routes[(TARGET,WALK_REF)]
    assert parent["shards"][walk["shard_index"]]["sha256"]==walk_proof["shard_sha256"]
    assert sha(catalog.parent/walk_proof["shard"])==walk_proof["shard_sha256"]
    target_routes={r["resref"]:r for r in parent["directory"] if r["animation_id"]==TARGET}
    components=parent["components"].copy()
    shards=parent["shards"].copy()
    animations=[dict(a) for a in parent["animations"]]
    target,=[a for a in animations if a["animation_id"]==TARGET]
    target_components=set(target["component_indices"])
    other_components={i for a in animations if a["animation_id"]!=TARGET for i in a["component_indices"]}
    changed={}
    out=ROOT/"assembled"
    out.mkdir(exist_ok=True)
    if (out/"report.json").exists():
        raise FileExistsError("Use a new run directory to replace a completed assembly.")
    probe=out/"probe-assets"
    probe.mkdir(exist_ok=True)
    shutil.copyfile(catalog.parent/walk_proof["shard"],probe/walk_proof["shard"])
    (out/"probe-oracle.txt").write_bytes((WALK/"probe-oracle.txt").read_bytes())
    with (out/"probe-oracle.txt").open("ab") as oracle:
        for ref,row in sorted(rows.items()):
            result=row["output"]
            original=source[ref]
            old=target_routes[ref]
            assert row["native_shard"]==original["sha256"]==parent["shards"][old["shard_index"]]["sha256"]
            if not result:
                continue
            assert old["component_index"] in other_components
            leaf=ROOT/"shards"/result["registry"]
            verify_leaf(catalog.parent/Path(original["registry"]).name,leaf,row)
            index,cidx=len(shards),len(components)
            shard=dict(index=index,registry="iee-assets/creature-sprites/"+result["registry"],
                       sha256=result["sha256"],crc32=result["crc32"],resource_count=1,
                       frame_count=result["frames"],index_bytes=result["index_bytes"],registry_bytes=result["bytes"])
            components.append(dict(index=cidx,digest=reg.catalog_component_digest(
                2,[reg.catalog_shard_entry_bytes(shard,None)]),shard_start=index,shard_count=1,resource_count=1,
                                   frame_count=shard["frame_count"],index_bytes=shard["index_bytes"],
                                   registry_bytes=shard["registry_bytes"]))
            shards.append(shard)
            target_components.add(cidx)
            changed[(TARGET,ref)]=dict(old,component_index=cidx,shard_index=index,resource_ordinal=0)
            shutil.copyfile(leaf,probe/leaf.name)
            oracle.write((ROOT/"per-shard"/f"{ref}.oracle").read_bytes())
    directory=[changed.get((r["animation_id"],r["resref"]),r) for r in parent["directory"]]
    stale={old_routes[k]["component_index"] for k in changed}
    target_components-=stale-{r["component_index"] for r in directory if r["animation_id"]==TARGET}
    target["component_indices"]=sorted(target_components)
    assert {i for a in animations for i in a["component_indices"]}==set(range(len(components)))
    output=out/catalog.name
    info=reg.write_registry_catalog_index(output,2,animations,components,shards,directory,[c["digest"] for c in components],{})
    actual=reg.read_sealed_catalog_index(output,info["sha256"])
    new_routes={(r["animation_id"],r["resref"]):r for r in actual["directory"]}
    assert old_routes.keys()==new_routes.keys()
    assert {(k,new_routes[k]["shard_index"]) for k in old_routes if old_routes[k]!=new_routes[k]}=={
        (k,value["shard_index"]) for k,value in changed.items()}
    assert actual["shards"][:len(parent["shards"])]==parent["shards"]
    assert actual["components"][:len(parent["components"])]==parent["components"]
    assert [a["animation_id"] for a,b in zip(actual["animations"],parent["animations"],strict=True) if a!=b]==[TARGET]
    assert sha(catalog)==active["catalog_sha256"]
    shutil.copyfile(output,probe/catalog.name)
    definitions={f["bam_prefix"]:f["layer_kind"] for f in load(SCOPE)["families"]}
    summary=collections.defaultdict(collections.Counter)
    fields=("native_frames","native_slots","frames_added","interpolated_slots","gpu_pairs","shared_gpu_pairs",
            "pair_pixels","empty_or_placeholder","identical","unsafe_silhouette","seconds")
    for ref,row in rows.items():
        target_group=summary[definitions[ref[:5]]]
        target_group.update({"bam":1,"modified":bool(row["output"]),
                             "bytes":row["output"]["bytes"] if row["output"] else 0,
                             **{k:row.get(k,0) for k in fields}})
    totals=sum(summary.values(),collections.Counter())
    hardware=[load(p) for p in sorted(ROOT.glob("motion-*.json"))]
    attempts=[json.loads(line) for line in (ROOT/"timing-attempts.jsonl").read_text().splitlines()]
    completed_attempts=[t for t in attempts if t["completed"]]
    active_processing=sum(a["seconds"] for a in completed_attempts)
    result=dict(status="generated-awaiting-ingame-test",catalog_sha256=info["sha256"],
                parent_path=str(catalog),parent_sha256=active["catalog_sha256"],animation=TARGET,
                scope=dict(bams=len(plan),retained_walk=walk_proof["intermediates"],remaining_changed=len(changed),
                           retained_native_due_to_no_intermediate=sorted(ref for ref in rows if not rows[ref]["output"])),
                production=dict(totals=totals,by_layer=summary,attempts=attempts,seconds=round(active_processing,3),
                                retained_walk_s=walk_proof["elapsed_s"],
                                total_with_walk_s=round(active_processing+walk_proof["elapsed_s"],3),
                                engine_builds=hardware,engine_build_total_s=round(sum(x["seconds"] for x in hardware),3)),
                verified_native=dict(bams=len(changed),preservation="byte-identical native descriptors, compressed planes and cycles",
                                     slots_in_oracle=sum(rows[k[1]]["native_slots"] for k in changed)+walk_proof["validated_native_slots"],
                                     intercalated_slots_in_oracle=totals["interpolated_slots"]+walk_proof["intermediates"]),
                inventory=load(ROOT/"inventory.json")["scopes"],assembly_s=round(time.perf_counter()-started,3))
    (out/"report.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("inventory",)},ensure_ascii=False),flush=True)


if __name__=="__main__":
    main()
