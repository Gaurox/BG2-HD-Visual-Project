"""Summarize the completed read-only audit; output only CSV/JSON evidence."""
from __future__ import annotations

import collections
import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
WORK = Path(sys.argv[1])


def write_csv(name, rows):
    rows = list(rows)
    if not rows:
        return
    with (OUT / name).open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter=";")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ",".join(map(str, v)) if isinstance(v, (list, tuple)) else v
                             for k, v in row.items()})


info = json.loads((WORK / "info.json").read_text(encoding="utf-8"))
records = {r["job"]: r for r in map(json.loads, (WORK / "results.jsonl").open(encoding="utf-8"))}
assert not any(r["errors"] for r in records.values())
data = {kind: [x for job in records.values() if job["kind"] == kind for x in job["resources"]]
        for kind in ("hd", "stock")}
groups = {kind: [x for job in records.values() if job["kind"] == kind for x in job["groups"]]
          for kind in ("hd", "stock")}
inventory = {r["animation_id"]: r for r in csv.DictReader(
    (ROOT / "sprite/index/sprite_animations.csv").open(encoding="utf-8-sig"))}


def summarize_rows(kind):
    rows = data[kind]
    assert len(rows) == info[kind + "_resources"] == len({r["id"] for r in rows})
    assert sum(r["frames"] for r in rows) == info[kind + "_frames"]
    assert not any(g["skipped_poses"] or g["cycle_mismatches"] for g in groups[kind])
    affected = [r for r in rows if r["affected_reachable"]]
    animations = {a for r in rows for a in r["animation_ids"]}
    affected_animations = {a for r in affected for a in r["animation_ids"]}
    thresholds = (1, 4, 16, 64, 256)
    severity = {}
    for threshold in thresholds:
        selected = [r for r in rows if r["max_reachable_pixels"] >= threshold]
        severity[str(threshold)] = dict(resources=len(selected),
            animations=len({a for r in selected for a in r["animation_ids"]}))
    return dict(resources=len(rows), resources_with_reachable_frames=sum(
        bool(r["native_frames"] + r["intermediate_frames"]) for r in rows),
        distinct_resrefs=len({r["resref"] for r in rows}),
        affected_resources=len(affected), affected_distinct_resrefs=len({r["resref"] for r in affected}),
        animations=len(animations), affected_animations=len(affected_animations),
        stored_affected_resources=sum(bool(r["affected_frames"]) for r in rows),
        stored_frames=sum(r["frames"] for r in rows),
        stored_affected_frames=sum(r["affected_frames"] for r in rows),
        reachable_frames=sum(r["native_frames"] + r["intermediate_frames"] for r in rows),
        reachable_affected_frames=sum(r["affected_reachable"] for r in rows),
        native_frames=sum(r["native_frames"] for r in rows),
        native_affected_frames=sum(r["affected_native"] for r in rows),
        intermediate_frames=sum(r["intermediate_frames"] for r in rows),
        intermediate_affected_frames=sum(r["affected_intermediate"] for r in rows),
        intermediate_only_resources=sum(r["affected_intermediate"] != 0 and r["affected_native"] == 0
                                       for r in rows),
        spatial_groups=len(groups[kind]), spatial_affected_groups=sum(bool(g["affected_poses"]) for g in groups[kind]),
        spatial_poses=sum(g["poses"] for g in groups[kind]),
        spatial_affected_poses=sum(g["affected_poses"] for g in groups[kind]),
        severity_thresholds=severity)


summary = {kind: summarize_rows(kind) for kind in data}
stock_by_name = {r["resref"]: r for r in data["stock"]}
stock_by_hash = collections.defaultdict(list)
for r in data["stock"]:
    for sha in {r["sha256"].lower(), r["source_sha256"].lower()}:
        stock_by_hash[sha].append(r)
crosswalk = collections.Counter()
for r in data["hd"]:
    sha = r["source_sha256"].lower()
    exact = stock_by_name.get(r["resref"])
    refs = ([exact] if exact and sha in
            (exact["sha256"].lower(), exact["source_sha256"].lower()) else stock_by_hash[sha])
    r["stock_matching_sha"] = bool(refs)
    r["stock_matching_resrefs"] = sorted({x["resref"] for x in refs})
    r["stock_native_overlap_frames"] = None
    r["hd_native_frames_without_stock_candidate"] = None
    if refs:
        crosswalk["matched_resources"] += 1
        crosswalk["matched_affected_resources"] += bool(r["affected_reachable"])
        hd = set(r["affected_native_indices"])
        stock = {i for ref in refs for i in ref["affected_native_indices"]}
        overlap, different = hd & stock, hd - stock
        r["stock_native_overlap_frames"] = len(overlap)
        r["hd_native_frames_without_stock_candidate"] = len(different)
        crosswalk["matched_resources_with_affected_native_frames"] += bool(hd)
        crosswalk["resources_with_same_frame_candidate"] += bool(overlap)
        crosswalk["resources_with_different_native_frame_topology"] += bool(different)
        crosswalk["resources_with_only_different_native_frame_topology"] += bool(different and not overlap)
        crosswalk["same_frame_candidates"] += len(overlap)
        crosswalk["different_native_frame_topology"] += len(different)
    else:
        crosswalk["unmatched_resources"] += 1
        crosswalk["unmatched_affected_resources"] += bool(r["affected_reachable"])

animations = {}
for aid, entry in inventory.items():
    animations[aid] = dict(animation_id=aid, symbol=entry["ids_symbol"], owner=entry["hd_dll_owner"],
                           v12_dragon=(0x1200 <= int(aid, 16) <= 0x1208))
for kind in ("hd", "stock"):
    index = collections.defaultdict(list)
    for r in data[kind]:
        for aid in r["animation_ids"]:
            index[aid].append(r)
    for aid, row in animations.items():
        members = index[aid]
        worst = max(members, key=lambda x: x["max_reachable_pixels"], default=None)
        row.update({f"{kind}_resources": len(members),
                    f"{kind}_candidate_resources": sum(bool(r["affected_reachable"]) for r in members),
                    f"{kind}_affected_reachable_frames": sum(r["affected_reachable"] for r in members),
                    f"{kind}_max_reachable_pixels": worst["max_reachable_pixels"] if worst else None,
                    f"{kind}_worst_resref": worst["resref"] if worst and worst["max_reachable_pixels"] else "",
                    f"{kind}_worst_frame": worst["worst_reachable_frame"] if worst else None,
                    f"{kind}_profile": worst["profile"] if worst else None})

write_csv("animations.csv", sorted(animations.values(), key=lambda r: int(r["animation_id"], 16)))
for kind in ("hd", "stock"):
    write_csv(f"resources-{kind}.csv", sorted(data[kind],
        key=lambda r: (-r["max_reachable_pixels"], r["resref"], r["id"])))
write_csv("spatial-groups.csv", [dict(kind=kind, **row)
                                for kind in ("hd", "stock") for row in groups[kind]])

summary["native_hd_crosswalk"] = dict(crosswalk)
summary["catalog_sha256"] = info["catalog_sha256"]
summary["inventory_ids"] = len(inventory)
summary["stock_ids_without_mapped_bams"] = sum(not r["stock_resources"] for r in animations.values())
summary["hd_associations"] = info["hd_associations"]
summary["jobs"] = len(records)
summary["errors"] = 0
summary["hd_remaining_candidate_animations_after_v12"] = sum(
    r["hd_candidate_resources"] > 0 and not r["v12_dragon"] for r in animations.values())
summary["hd_top_non_dragon"] = sorted(
    (r for r in animations.values() if not r["v12_dragon"] and r["hd_candidate_resources"]),
    key=lambda r: -r["hd_max_reachable_pixels"])[:25]
(OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps({k: v for k, v in summary.items() if k != "hd_top_non_dragon"}, indent=2))
