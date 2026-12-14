"""Assemble the 30 fps Character pack catalog from the installed Steam dev catalog (no install).

- Every route of a Character model (owner 1) whose resref has a pack sheet moves to that sheet. One component per sheet,
  shared by every model routing the resref. A sheet already present in the parent (the 0x6110 private sheets are
  byte-identical) keeps its component.
- Components left without any route (replaced native Character sheets) are dropped; the remaining ones keep their order.
- Non-Character routes and the Character resrefs outside the pack (WQ?H6*, WQ?ZW*) keep their sheet.
- Writes assembled/{CreatureSprites-XN.catalog, report.json, probe-assets/, probe-oracle.txt}. Probe assets are hard
  links to the pack sheets; the oracle spreads the 4 398 resrefs over their models (one model per resref).

Requires a runtime accepting 256 MiB logical Character sheets and 8 192 frames per resource (DLL 4EF8275D…).
Run from the project root: py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/assemble.py
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))

import run_creature_sprite_x2 as reg  # noqa: E402
from workspace_paths import get_path  # noqa: E402

RUN = ROOT / ".work/character-rife-pack-20261215-v1"
OUT = RUN / "assembled"
PARENT_SHA = "1A4D001D4B363AF5C9A9FC5EC33A726E6192CA07EF3C948696857F38FC20ED4E"
PREFIX = "iee-assets/creature-sprites/"


def sha_file(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def main():
    start = time.perf_counter()
    if (OUT / "report.json").exists():
        raise FileExistsError("Assemblage déjà terminé : utiliser un nouveau dossier pour le remplacer.")
    game = Path(get_path("bg2ee_game_root", required=True))
    source = game / PREFIX / "CreatureSprites-XN.catalog"
    parent = reg.read_sealed_catalog_index(source, PARENT_SHA)
    character = {a["animation_id"] for a in parent["animations"] if a["owner"] == 1}
    assert len(character) == 78
    pack = {}
    for path in sorted((RUN / "per-ref").glob("*.json")):
        row = json.loads(path.read_bytes())
        assert row["status"] == "done" and row["output"], path.name
        pack[row["ref"]] = row
    assert len(pack) == 4398

    # Pack sheets: verify bytes, then build shard entries.
    pack_shard = {}
    for ref, row in pack.items():
        out = row["output"]
        sheet = RUN / "shards" / out["registry"]
        assert sheet.stat().st_size == out["bytes"] and sha_file(sheet) == out["sha256"], ref
        assert out["registry"] == reg.catalog_shard_filename(out["sha256"])
        pack_shard[ref] = dict(registry=PREFIX + out["registry"], sha256=out["sha256"], crc32=out["crc32"],
                               resource_count=1, frame_count=out["frames"], index_bytes=out["index_bytes"],
                               registry_bytes=out["bytes"])
    component_of_shard = {c["shard_start"]: c["index"] for c in parent["components"]}
    by_sha = {s["sha256"]: component_of_shard[s["index"]] for s in parent["shards"]}

    # Route every directory entry to a component key.
    def key_of(route):
        if route["animation_id"] in character and route["resref"] in pack:
            sha = pack_shard[route["resref"]]["sha256"]
            return ("old", by_sha[sha]) if sha in by_sha else ("pack", route["resref"])
        return ("old", route["component_index"])
    keyed = [(route, key_of(route)) for route in parent["directory"]]
    used = {k for _, k in keyed}
    kept = [c for c in parent["components"] if ("old", c["index"]) in used]
    new_refs = sorted({k[1] for k in used if k[0] == "pack"})
    components, shards, index_of = [], [], {}
    for old in kept:
        shard = dict(parent["shards"][old["shard_start"]])
        assert old["shard_count"] == 1 and shard["resource_count"] == 1
        index_of[("old", old["index"])] = len(components)
        components.append(dict(old, index=len(components), shard_start=len(shards)))
        shards.append(dict(shard, index=len(shards)))
    for ref in new_refs:
        shard = dict(pack_shard[ref], index=len(shards))
        index_of[("pack", ref)] = len(components)
        components.append(dict(index=len(components), digest=reg.catalog_component_digest(
            2, [reg.catalog_shard_entry_bytes(shard, None)]), shard_start=len(shards), shard_count=1,
            resource_count=1, frame_count=shard["frame_count"], index_bytes=shard["index_bytes"],
            registry_bytes=shard["registry_bytes"]))
        shards.append(shard)
    directory = []
    for route, k in keyed:
        c = index_of[k]
        directory.append(dict(route, component_index=c, shard_index=components[c]["shard_start"], resource_ordinal=0))
    members = collections.defaultdict(set)
    for route in directory:
        members[route["animation_id"]].add(route["component_index"])
    animations = [dict(a, component_indices=sorted(members[a["animation_id"]])) for a in parent["animations"]]
    assert {i for a in animations for i in a["component_indices"]} == set(range(len(components)))
    limits = dict(components=(len(components), reg.MAX_REGISTRY_CATALOG_COMPONENTS),
                  shards=(len(shards), reg.MAX_REGISTRY_CATALOG_SHARDS),
                  frames=(sum(c["frame_count"] for c in components), reg.MAX_REGISTRY_CATALOG_FRAMES),
                  resources=(sum(c["resource_count"] for c in components), reg.MAX_REGISTRY_CATALOG_RESOURCES),
                  memberships=(sum(len(a["component_indices"]) for a in animations), reg.MAX_REGISTRY_CATALOG_MEMBERSHIPS))
    over = {k: v for k, v in limits.items() if v[0] > v[1]}
    assert not over, over

    OUT.mkdir(parents=True, exist_ok=True)
    output = OUT / source.name
    info = reg.write_registry_catalog_index(output, 2, animations, components, shards, directory,
                                            [c["digest"] for c in components], {})
    actual = reg.read_sealed_catalog_index(output, info["sha256"])

    # Independent read-back checks against the parent.
    old_routes = {(r["animation_id"], r["resref"]): r for r in parent["directory"]}
    new_routes = {(r["animation_id"], r["resref"]): r for r in actual["directory"]}
    assert old_routes.keys() == new_routes.keys()
    old_sha = lambda r: parent["shards"][r["shard_index"]]["sha256"]  # noqa: E731
    new_sha = lambda r: actual["shards"][r["shard_index"]]["sha256"]  # noqa: E731
    counts = collections.Counter()
    for k, old in old_routes.items():
        new = new_routes[k]
        if k[0] in character and k[1] in pack:
            assert new_sha(new) == pack[k[1]]["output"]["sha256"], k
            counts["character_routes_on_pack"] += 1
            counts["unchanged_0x6110_private" if new_sha(new) == old_sha(old) else "rerouted"] += 1
        else:
            assert new_sha(new) == old_sha(old) and new["resource_ordinal"] == old["resource_ordinal"], k
            counts["unchanged_other_routes"] += 1
    dropped = [c for c in parent["components"] if ("old", c["index"]) not in used]
    assert all(parent["shards"][c["shard_start"]]["sha256"] not in {s["sha256"] for s in actual["shards"]}
               for c in dropped)
    assert sha_file(source) == PARENT_SHA

    # Probe assets (hard links) and oracle: one model per resref, spread over the models.
    probe = OUT / "probe-assets"
    probe.mkdir(exist_ok=True)
    os.link(output, probe / output.name) if not (probe / output.name).exists() else None
    models_of = collections.defaultdict(list)
    for r in actual["directory"]:
        if r["animation_id"] in character and r["resref"] in pack:
            models_of[r["resref"]].append(r["animation_id"])
    slots = intermediates = 0
    with (OUT / "probe-oracle.txt").open("w", encoding="ascii", newline="\n") as oracle:
        for n, ref in enumerate(sorted(pack)):
            sheet = RUN / "shards" / pack[ref]["output"]["registry"]
            if not (probe / sheet.name).exists():
                os.link(sheet, probe / sheet.name)
            model = sorted(models_of[ref])[n % len(models_of[ref])].removeprefix("0x")
            for line in (RUN / "per-ref" / f"{ref}.oracle").read_text().splitlines():
                oracle.write(model + line[line.index(" "):] + "\n")
                slots += 1
                intermediates += not line.endswith(" -1")
    report = dict(status="assembled-not-installed", catalog_sha256=info["sha256"], parent_sha256=PARENT_SHA,
                  parent_path=str(source), character_models=len(character), pack_resrefs=len(pack),
                  components_dropped=len(dropped), components_new=len(new_refs), components_kept=len(kept),
                  limits={k: dict(value=v[0], maximum=v[1]) for k, v in limits.items()},
                  totals={k: info.get(k) for k in ("total_resources", "total_frames", "total_index_bytes",
                                                   "total_registry_bytes")},
                  routes=dict(counts), probe=dict(resrefs=len(pack), slots=slots, intermediates=intermediates),
                  required_dll="4EF8275D4755F6B1A96B256E0E1736C3E5F9FA31CE9ED8C0F335B90BA2E64BC9",
                  seconds=round(time.perf_counter() - start, 2))
    (OUT / "report.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=1))


if __name__ == "__main__":
    main()
