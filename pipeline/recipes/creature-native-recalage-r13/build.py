"""Apply the confirmed native-frame recalage to a creature family."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import argparse
from functools import partial
import json
from pathlib import Path

import recalage as patch


FAMILY_OWNERS = {"monster_layered": 8, "monster_old": 7, "monster_large": 10,
                 "ambient": 12, "static": 13, "town_static": 14,
                 "flying": 15, "monster_ankheg": 9, "monster_wyvern": 11}
WORK = patch.ROOT / ".work/clua-sprites-r13"
REG = patch.reg


def build_sheet(source, out, source_dir=patch.SOURCE, guarded_digests=frozenset()):
    stats = Counter()
    leaf = source_dir / Path(source["registry"]).name
    resource = patch.load_leaf(leaf, source["sha256"])
    rebuild = patch.rebuild_guarded if source["sha256"] in guarded_digests else patch.rebuild
    result = rebuild(source, resource, stats, out)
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
    parser.add_argument("--family", choices=FAMILY_OWNERS, nargs="+", default=["monster_layered"])
    parser.add_argument("--previous", type=Path, default=WORK / "character-old-full-v1")
    parser.add_argument("--active-catalog", type=Path,
                        help="Build from this catalogue and its adjacent installed shards.")
    parser.add_argument("--guard-report", nargs="+", type=Path, default=[],
                        help="Additionally fix isolated light texels identified in independent families.")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    out = args.out.resolve()
    (out / "shards").mkdir(parents=True)
    if args.active_catalog:
        catalog = args.active_catalog.resolve(strict=True)
        parent = patch.hashlib.sha256(catalog.read_bytes()).hexdigest().upper()
        source_dir = catalog.parent
    else:
        previous = json.loads((args.previous / "catalog.json").read_text())
        parent = previous["catalog_sha256"]
        catalog = args.previous / patch.CATALOG
        source_dir = patch.SOURCE
    active = REG.read_sealed_catalog_index(catalog, parent)
    installed = route_map(active)
    owners = {FAMILY_OWNERS[family] for family in args.family}
    ids = {a["animation_id"] for a in active["animations"] if a["owner"] in owners}
    family = {k: digest for k, digest in installed.items() if k[0] in ids}
    if not family:
        raise ValueError(f"Aucune feuille pour la famille {args.family}.")
    assert {a for a, _ in family} == ids
    guarded_owners = {2, 3, 9, 11, 14, 15}
    guarded_ids = {a["animation_id"] for a in active["animations"] if a["owner"] in guarded_owners}
    guarded_digests = set()
    for path in args.guard_report:
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["status"] == "audited" and row.get("isolated_slots", 0) and set(row["owners"]) <= guarded_owners:
                guarded_digests.add(row["sha256"])
    guarded_routes = {k: digest for k, digest in installed.items()
                      if k[0] in guarded_ids and digest in guarded_digests}
    guarded_digests.difference_update(family.values())
    family.update(guarded_routes)
    allowed_ids = ids | {a for a, _ in guarded_routes}
    original_sheets = {s["sha256"]: s for s in active["shards"]}
    sources = [original_sheets[digest] for digest in sorted(set(family.values()))]
    seeded = {}
    stats = Counter()
    new = {}
    print(f"{len(family)} routes, {len(sources)} feuilles à examiner, {len(seeded)} déjà examinées", flush=True)
    with ProcessPoolExecutor(max_workers=5) as pool:
        results = pool.map(partial(build_sheet, out=out, source_dir=source_dir,
                                   guarded_digests=guarded_digests), sources, chunksize=4)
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
    assert all(desired[k] == installed[k] for k in installed if k[0] not in allowed_ids)
    updated = {k: digest for k, digest in desired.items() if digest != installed[k]}
    print("Routes modifiées", dict(Counter(a for a, _ in updated)), flush=True)
    sha = write_catalog(active, [dict(r) for r in active["directory"]], new, desired, out)
    report = dict(parent_catalog_sha256=parent, catalog_sha256=sha, counts=dict(stats),
                  corrected={digest: digest for digest in sorted(new)},
                  checked_routes=len(family), guarded_candidate_sheets=len(guarded_digests),
                  updated_routes={f"{a} {ref}": digest for (a, ref), digest in updated.items()},
                  reused_routes=sum(digest not in new for digest in updated.values()))
    (out / "catalog.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(sha, f"{len(new)} nouvelles feuilles, {report['reused_routes']} routes réutilisées", flush=True)


if __name__ == "__main__":
    main()
