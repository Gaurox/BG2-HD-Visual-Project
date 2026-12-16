"""Apply the confirmed native-frame recalage to a creature family."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import argparse
from functools import partial
import json
from pathlib import Path

import recalage as patch


FAMILY_OWNERS = {"monster_layered": 8, "monster_old": 7, "monster_large": 10}
WORK = patch.ROOT / ".work/clua-sprites-r13"
REG = patch.reg


def build_sheet(source, out):
    stats = Counter()
    leaf = patch.SOURCE / Path(source["registry"]).name
    resource = patch.load_leaf(leaf, source["sha256"])
    result = patch.rebuild(source, resource, stats, out)
    if result:
        result["registry"] = REG.catalog_shard_filename(result["sha256"])
    return resource["resref"], resource["version"], result, stats


def route_map(index):
    return {(r["animation_id"], r["resref"]): index["shards"][r["shard_index"]]["sha256"]
            for r in index["directory"]}


def write_catalog(active, directory, leaves, desired, out):
    components = [dict(c) for c in active["components"]]
    shards = [dict(s) for s in active["shards"]]
    positions = {}
    for c in components:
        for si in range(c["shard_start"], c["shard_start"] + c["shard_count"]):
            positions[shards[si]["sha256"]] = (c["index"], si)
    for digest, shard in leaves.items():
        if digest not in positions:
            positions[digest] = (len(components), len(shards))
            components.append(dict(index=len(components), shard_start=len(shards), shard_count=1))
            shards.append(shard)

    for r in directory:
        digest = desired[(r["animation_id"], r["resref"])]
        r["component_index"], r["shard_index"] = positions[digest]

    used = {r["component_index"] for r in directory}
    compact_components, compact_shards, ids = [], [], {}
    totals = ("resource_count", "frame_count", "index_bytes", "registry_bytes")
    for c in components:
        if c["index"] not in used:
            continue
        start = c["shard_start"]
        items = shards[start:start + c["shard_count"]]
        ids[c["index"]] = (len(compact_components), len(compact_shards) - start)
        digest = REG.catalog_component_digest(
            active["scale"], [REG.catalog_shard_entry_bytes(s, None) for s in items])
        compact_components.append(dict(
            index=len(compact_components), shard_start=len(compact_shards),
            shard_count=len(items), digest=digest,
            **{t: sum(s[t] for s in items) for t in totals}))
        compact_shards.extend(items)
    memberships = defaultdict(set)
    for r in directory:
        ci, offset = ids[r["component_index"]]
        r.update(component_index=ci, shard_index=r["shard_index"] + offset)
        memberships[r["animation_id"]].add(ci)
    animations = [dict(a, component_indices=sorted(memberships[a["animation_id"]]))
                  for a in active["animations"]]
    path = out / patch.CATALOG
    report = REG.write_registry_catalog_index(
        path, active["scale"], animations, compact_components, compact_shards, directory,
        [c["digest"] for c in compact_components], {})
    checked = REG.read_sealed_catalog_index(path, report["sha256"])
    assert route_map(checked) == desired
    return report["sha256"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--family", choices=FAMILY_OWNERS, default="monster_layered")
    parser.add_argument("--previous", type=Path, default=WORK / "character-old-full-v1")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    (out / "shards").mkdir(parents=True)
    previous = json.loads((args.previous / "catalog.json").read_text())
    parent = previous["catalog_sha256"]
    active = REG.read_sealed_catalog_index(args.previous / patch.CATALOG, parent)
    installed = route_map(active)
    owner = FAMILY_OWNERS[args.family]
    ids = {a["animation_id"] for a in active["animations"] if a["owner"] == owner}
    family = {k: digest for k, digest in installed.items() if k[0] in ids}
    if not family:
        raise ValueError(f"Aucune feuille pour la famille {args.family}.")
    assert {a for a, _ in family} == ids
    original_sheets = {s["sha256"]: s for s in active["shards"]}
    sources = [original_sheets[digest] for digest in sorted(set(family.values()))]
    seeded = {}
    stats = Counter()
    new = {}
    print(f"{len(family)} routes, {len(sources)} feuilles à examiner, {len(seeded)} déjà examinées", flush=True)
    with ProcessPoolExecutor(max_workers=5) as pool:
        results = pool.map(partial(build_sheet, out=out), sources, chunksize=4)
        for i, (src, (ref, version, result, counts)) in enumerate(
                zip(sources, results, strict=True), 1):
            seeded[src["sha256"]] = result["sha256"] if result else src["sha256"]
            if result:
                new[result["sha256"]] = result
            stats.update(counts)
            stats[f"v{version}_examined"] += 1
            if i % 100 == 0 or i == len(sources):
                print(i, len(sources), dict(stats), flush=True)
    desired = dict(installed)
    desired.update({k: seeded[digest] for k, digest in family.items()})
    assert all(desired[k] == installed[k] for k in installed if k[0] not in ids)
    updated = {k: digest for k, digest in desired.items() if digest != installed[k]}
    print("Routes modifiées", dict(Counter(a for a, _ in updated)), flush=True)
    sha = write_catalog(active, [dict(r) for r in active["directory"]], new, desired, out)
    report = dict(parent_catalog_sha256=parent, catalog_sha256=sha, counts=dict(stats),
                  corrected={digest: digest for digest in sorted(new)},
                  checked_routes=len(family),
                  updated_routes={f"{a} {ref}": digest for (a, ref), digest in updated.items()},
                  reused_routes=sum(digest not in new for digest in updated.values()))
    (out / "catalog.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(sha, f"{len(new)} nouvelles feuilles, {report['reused_routes']} routes réutilisées", flush=True)


if __name__ == "__main__":
    main()
