"""Unique RIFE pair plan for the 78 playable Character models (no inference, read-only on the game).

Three independent sources are cross-checked per BAM:
  1. vanilla BAM read from the game (override, then chitin.key/BIF), strict decoder palette_oracle.read_bam_p8;
  2. playable dedup plan of 2026-10-01 (processing-plan.sqlite): frames, centres, cycles, model relations;
  3. installed native HD sheets (xBR x2 + Q3M K6) routed by the Steam dev catalog.

Pair identity = produce.py identity (6110 recipe): ordered (HD frame key left, HD frame key right), where the
HD key hashes descriptor[:5] + I + F. The RIFE/fit output depends only on that pair (fit palettes are global),
so one result serves every resref, model and slot carrying the pair. The vanilla pair (indices + used RGB +
centres) must map one-to-one onto it; any divergence is reported in checks.json.

Run from the project root:  py -3.11 -B pipeline/recipes/character-rife-pack-20261215-v1/plan.py
"""
from __future__ import annotations

import collections
import concurrent.futures
import hashlib
import json
import sqlite3
import struct
import sys
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "pipeline/scripts"), str(ROOT / "pipeline/recipes/character-rife-6110-20261214-v1")]

import palette_compact_registry as compact  # noqa: E402
import palette_oracle  # noqa: E402
import run_creature_sprite_x2 as registry  # noqa: E402
from workspace_paths import get_path  # noqa: E402

OUT = ROOT / ".work/character-rife-pack-20261215-v1"
PLAN_DB = ROOT / "docs/measurements/playable-palettized-frame-dedup-20261001-v1/processing-plan.sqlite"
AUTHORITY = ROOT / "output/characters-xbr-gpu-q3m-cpu-20261207-v1/candidat.json"
DONE_6110 = ROOT / ".work/character-rife-6110-complet-20261214-v1"
CATALOG_SHA = "1A4D001D4B363AF5C9A9FC5EC33A726E6192CA07EF3C948696857F38FC20ED4E"
BAM_TYPE = 0x03E8
EXCLUDED_CODES = ("H6", "ZW")  # 6110 scope: internal attack stock and incompatible wings
FRAME = struct.Struct("<HHhhB")


def closure(ref, cycle):
    # Same rule as character-rife-6110 inventory.closure.
    action = ref[5:]
    return ((action == "G11" and cycle < 9) or
            (action == "G1" and (9 <= cycle < 18 if ref.startswith("C") else cycle < 36)) or
            (action == "G12" and 18 <= cycle < 27) or
            (action == "G13" and 27 <= cycle < 36))


def bounds(geo):
    return (-2 * geo[2], -2 * geo[3], 2 * (geo[0] - geo[2]), 2 * (geo[1] - geo[3]))


def engine_size(a, b):
    l, t, r, d = bounds(a)
    ll, tt, rr, dd = bounds(b)
    w = max(128, ((max(r, rr) - min(l, ll) + 48 + 63) // 64) * 64)
    h = max(128, ((max(d, dd) - min(t, tt) + 48 + 63) // 64) * 64)
    size = max(w, h)
    return 384 if size == 320 else size


def unpack_hd(meta):
    name, source, nf, nc = struct.unpack_from("<8s32sII", meta, 32)
    import palette_registry as v6
    stop = 80 + nf * v6.FRAME_BYTES
    desc = list(v6.FRAME.iter_unpack(meta[80:stop]))
    cycles, pos = [], stop
    for _ in range(nc):
        size, = struct.unpack_from("<I", meta, pos)
        pos += 4
        cycles.append(list(struct.unpack_from(f"<{size}I", meta, pos)))
        pos += size * 4
    assert pos == len(meta)
    return name.rstrip(b"\0").decode(), source.hex().upper(), desc, cycles


def analyse(task):
    """Worker: one resref, all three sources. Returns compact keys and the pair list."""
    ref, raw, hd_path, hd_sha, plan = task
    issues = collections.Counter()
    # 1. vanilla
    bam = palette_oracle.read_bam_p8(raw)
    raw_sha = hashlib.sha256(raw).hexdigest()
    canonical_sha = hashlib.sha256(bam["canonical"]).hexdigest()
    if raw_sha != plan["source_sha256"]:
        issues["vanilla_source_sha_differs_from_plan"] += 1
    if canonical_sha != plan["canonical_sha256"]:
        issues["vanilla_canonical_sha_differs_from_plan"] += 1
    tr = bam["transparent"]
    rgb = bam["palette_rgb"]
    vkeys, vcontent, vindex = [], [], []
    for f in bam["frames"]:
        idx = f["indices"]
        used = np.unique(idx)
        body = idx.tobytes() + used.tobytes() + rgb[used].tobytes()
        vcontent.append(hashlib.sha256(struct.pack("<HHB", f["width"], f["height"], tr) + body).digest()[:16])
        geo = struct.pack("<HHhhB", f["width"], f["height"], f["center_x"], f["center_y"], tr)
        vkeys.append(hashlib.sha256(geo + body).digest()[:16])
        vindex.append(hashlib.sha256(geo + idx.tobytes()).digest()[:16])
    vcycles = [c["frame_indices"] for c in bam["cycles"]]
    # 2. plan sqlite
    if plan["frames"] != [(f["center_x"], f["center_y"]) for f in bam["frames"]]:
        issues["plan_centres_or_count_differ"] += 1
    if plan["cycles"] != vcycles:
        issues["plan_cycles_differ"] += 1
    # 3. installed native HD sheet
    blob = Path(hd_path).read_bytes()
    if hashlib.sha256(blob).hexdigest().upper() != hd_sha:
        issues["hd_sheet_sha_differs"] += 1
    meta, planes = compact.expand_metadata(blob)
    name, source, desc, cycles = unpack_hd(meta)
    if name != ref:
        issues["hd_name_differs"] += 1
    if source.lower() not in (raw_sha, canonical_sha):
        issues["hd_source_identity_not_vanilla"] += 1
    if cycles != vcycles:
        issues["hd_cycles_differ_from_vanilla"] += 1
    if len(desc) != len(bam["frames"]):
        issues["hd_frame_count_differs"] += 1
    hkeys, visible, pos = [], [], 0
    for k, row in enumerate(desc):
        w, h = row[:2]
        stored = []
        for size_at, codec_at in ((8, 5), (266, 267)):
            n, code = row[size_at], row[codec_at]
            part = planes[pos:pos + n]
            pos += n
            stored.append(zlib.decompress(part) if code == 2 else part)
        I = np.frombuffer(stored[0], np.uint8)
        F = np.frombuffer(stored[1], np.uint8) if stored[1] else np.zeros_like(I)
        hkeys.append(hashlib.sha256(FRAME.pack(*row[:5]) + I.tobytes() + F.tobytes()).digest()[:16])
        visible.append(bool(np.any(I >= 2)) and not ((w, h) == (1, 1) and np.all(I == 2)))
        if k < len(bam["frames"]):
            f = bam["frames"][k]
            native = (f["width"], f["height"], f["center_x"], f["center_y"])
            if f["width"] and f["height"] and tuple(row[:4]) != native:
                issues["hd_geometry_differs_from_vanilla"] += 1
    if pos != len(planes):
        issues["hd_planes_not_consumed"] += 1
    # Pairs, produce.py rules
    pairs = {}
    for c, cy in enumerate(cycles):
        if len(cy) < 2:
            continue
        following = cy[1:] + cy[:1] if closure(ref, c) else cy[1:]
        for s, (i, j) in enumerate(zip(cy, following)):
            if not visible[i] or not visible[j] or hkeys[i] == hkeys[j]:
                continue
            key = (hkeys[i], hkeys[j])
            if key not in pairs:
                pairs[key] = [i, j, vkeys[i], vkeys[j], engine_size(desc[i], desc[j]), []]
            pairs[key][5].append((c, s))
    return dict(ref=ref, issues=dict(issues), vkeys=vkeys, vcontent=vcontent, vindex=vindex, hkeys=hkeys,
                cycles_sig=hashlib.sha256(json.dumps(cycles).encode()).digest()[:16],
                frames=len(desc), slots=sum(map(len, cycles)),
                pairs=[(k[0], k[1], *v) for k, v in pairs.items()])


def load_plan(db):
    res = {r: dict(resource_id=i, source_sha256=s, canonical_sha256=c, frames=[], cycles=[])
           for i, r, s, c in db.execute("SELECT resource_id,resref,source_sha256,canonical_sha256 FROM resources")}
    by_id = {v["resource_id"]: v for v in res.values()}
    for rid, cx, cy in db.execute("SELECT resource_id,center_x,center_y FROM frames ORDER BY resource_id,frame_index"):
        by_id[rid]["frames"].append((cx, cy))
    for rid, blob in db.execute("SELECT resource_id,frame_indices_le_u16 FROM cycles ORDER BY resource_id,cycle_index"):
        by_id[rid]["cycles"].append(list(struct.unpack(f"<{len(blob) // 2}H", blob)))
    models = collections.defaultdict(set)
    for anim, ref in db.execute("SELECT m.animation_id,r.resref FROM model_resources JOIN models m USING(model_id) "
                                "JOIN resources r USING(resource_id)"):
        models[ref].add(anim)
    return res, models


def main():
    t0 = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    game = Path(get_path("bg2ee_game_root", required=True))
    db = sqlite3.connect(PLAN_DB.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    plan, plan_models = load_plan(db)
    authority = json.loads(AUTHORITY.read_bytes())["resources"]
    catalog = registry.read_sealed_catalog_index(game / "iee-assets/creature-sprites/CreatureSprites-XN.catalog",
                                                 CATALOG_SHA)
    ids = {a["animation_id"] for a in catalog["animations"] if a["owner"] == 1}
    routes = collections.defaultdict(set)
    route_sheet = {}
    for r in catalog["directory"]:
        if r["animation_id"] in ids:
            routes[r["resref"]].add(r["animation_id"])
            route_sheet[(r["animation_id"], r["resref"])] = catalog["shards"][r["shard_index"]]["sha256"]
    checks = collections.Counter()
    global_issues = []
    refs = sorted(plan)
    if set(refs) != set(authority) or set(refs) != set(routes):
        global_issues.append(dict(kind="resref_sets_differ", plan=len(refs), authority=len(authority),
                                  routes=len(routes)))
    for ref in refs:
        if routes.get(ref, set()) != plan_models.get(ref, set()):
            checks["ref_models_catalog_vs_plan_differ"] += 1
    # Routes: every non-0x6110 route must point at the authority native sheet.
    for (anim, ref), sha in route_sheet.items():
        if anim != "0x6110" and ref in authority and sha != authority[ref]["sha256"]:
            checks["route_not_on_authority_sheet"] += 1
    # Vanilla sources from the game itself.
    key = registry.KeyIndex(game)
    bams = key.resource_map(BAM_TYPE)
    by_bif = collections.defaultdict(list)
    for ref in refs:
        if (game / "override" / f"{ref}.bam").exists():
            checks["vanilla_from_override"] += 1
            by_bif["override"].append(ref)
        elif ref in bams:
            by_bif[key.bifs[(bams[ref][2] >> 20) & 0xFFF]].append(ref)
        else:
            global_issues.append(dict(kind="vanilla_missing", ref=ref))
    results = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=20) as pool:
        futures = []
        for bif, members in sorted(by_bif.items()):
            for ref in members:
                raw = ((game / "override" / f"{ref}.bam").read_bytes() if bif == "override"
                       else key.resolve(bams[ref])[0])
                rec = authority[ref]
                futures.append(pool.submit(analyse, (ref, raw, str(game / rec["registry"]), rec["sha256"],
                                                     plan[ref])))
            key._bif_cache.clear()
        for n, fut in enumerate(concurrent.futures.as_completed(futures), 1):
            row = fut.result()
            results[row["ref"]] = row
            if n % 500 == 0:
                print(f"{n}/{len(futures)} BAM · {time.perf_counter() - t0:.0f} s", flush=True)
    for row in results.values():
        checks.update(row["issues"])
    # Frame identity: vanilla (indices+used RGB+centres) <-> installed HD, both directions.
    # Index-only identity (no native RGB): Q3M Character reads indices with the shared fit palettes.
    v2h, h2v, i2h, h2i, rgb_only = {}, {}, {}, {}, set()
    for row in results.values():
        for v, x, h in zip(row["vkeys"], row["vindex"], row["hkeys"]):
            if v2h.setdefault(v, h) != h:
                checks["vanilla_frame_maps_to_two_hd_frames"] += 1
            if h2v.setdefault(h, v) != v:
                checks["hd_frame_shared_by_vanilla_frames_differing_in_rgb_only"] += 1
                rgb_only.add(h)
            if i2h.setdefault(x, h) != h:
                checks["vanilla_index_frame_maps_to_two_hd_frames"] += 1
            if h2i.setdefault(h, x) != x:
                checks["hd_frame_maps_to_two_vanilla_index_frames"] += 1
    # Identical BAMs under different resrefs, vanilla vs HD.
    vgroups = collections.defaultdict(list)
    hgroups = collections.defaultdict(list)
    for ref, row in results.items():
        vgroups[(tuple(row["vkeys"]), row["cycles_sig"])].append(ref)
        hgroups[(tuple(row["hkeys"]), row["cycles_sig"])].append(ref)
    v_multi = sorted(sorted(g) for g in vgroups.values() if len(g) > 1)
    h_multi = sorted(sorted(g) for g in hgroups.values() if len(g) > 1)
    if v_multi != h_multi:
        checks["identical_bam_groups_vanilla_vs_hd_differ"] += 1
    # Scope and pairs.
    def scope(ref):
        return "hors-equipement" if ref.startswith("WQ") and ref[3:5] in EXCLUDED_CODES else "monde"
    target_6110 = set(json.loads((DONE_6110 / "target-plan.json").read_bytes()))
    pairs = {}
    for ref in refs:
        row = results[ref]
        for hl, hr, i, j, vl, vr, size, slots in row["pairs"]:
            p = pairs.get((hl, hr))
            if p is None:
                p = pairs[(hl, hr)] = dict(vl=vl, vr=vr, size=size, refs=[], models=set(), slots=0,
                                           rep=(ref, i, j), done=False, in_scope=False)
            elif (p["vl"], p["vr"]) != (vl, vr):
                checks["hd_pair_shared_by_vanilla_pairs_differing_in_rgb_only"] += 1
            p["refs"].append(ref)
            p["models"] |= routes.get(ref, set())
            p["slots"] += len(slots)
            p["in_scope"] |= scope(ref) == "monde"
            p["done"] |= ref in target_6110
    vpairs = {(p["vl"], p["vr"]) for p in pairs.values()}
    if len(vpairs) != len(pairs):
        checks["vanilla_pair_count_differs_from_hd_pair_count"] += 1
    # Throughput measured on 0x6110 (GPU pair canvas pixels per wall second, finish included).
    reps = [json.loads(p.read_bytes()) for p in (DONE_6110 / "per-shard").glob("*.json")]
    px = sum(r["pair_pixels"] for r in reps)
    sec = sum(r["seconds"] for r in reps)
    rate = px / sec
    # Outputs.
    dbp = OUT / "plan.sqlite"
    dbp.unlink(missing_ok=True)
    out = sqlite3.connect(dbp)
    out.executescript("""
    CREATE TABLE pairs(pair_id INTEGER PRIMARY KEY, hd_left BLOB, hd_right BLOB, vanilla_left BLOB,
      vanilla_right BLOB, canvas INTEGER, in_scope INTEGER, done_6110 INTEGER, ref_count INTEGER,
      model_count INTEGER, slot_count INTEGER, models TEXT, rep_resref TEXT, rep_left INTEGER, rep_right INTEGER);
    CREATE TABLE resources(resref TEXT PRIMARY KEY, scope TEXT, models TEXT, frames INTEGER, slots INTEGER,
      unique_pairs INTEGER, first_owner_pairs INTEGER, hd_sheet TEXT, vanilla_source_sha256 TEXT);
    CREATE TABLE slots(resref TEXT, cycle INTEGER, slot INTEGER, pair_id INTEGER);
    """)
    ids_pair = {}
    for pid, ((hl, hr), p) in enumerate(pairs.items()):
        ids_pair[(hl, hr)] = pid
        out.execute("INSERT INTO pairs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (pid, hl, hr, p["vl"], p["vr"], p["size"], int(p["in_scope"]), int(p["done"]),
                     len(set(p["refs"])), len(p["models"]), p["slots"], ",".join(sorted(p["models"])), *p["rep"]))
    for ref in refs:
        row = results[ref]
        firsts = sum(1 for hl, hr, *_ in row["pairs"] if pairs[(hl, hr)]["rep"][0] == ref)
        out.execute("INSERT INTO resources VALUES(?,?,?,?,?,?,?,?,?)",
                    (ref, scope(ref), ",".join(sorted(routes.get(ref, ()))), row["frames"], row["slots"],
                     len(row["pairs"]), firsts, authority[ref]["sha256"], plan[ref]["source_sha256"]))
        out.executemany("INSERT INTO slots VALUES(?,?,?,?)",
                        [(ref, c, s, ids_pair[(hl, hr)]) for hl, hr, *_, slots in row["pairs"] for c, s in slots])
    out.commit()
    out.close()

    def agg(sel):
        rows = [p for p in pairs.values() if sel(p)]
        shapes = collections.Counter(p["size"] for p in rows)
        pix = sum(p["size"] ** 2 for p in rows)
        return dict(pairs=len(rows), slots=sum(p["slots"] for p in rows), canvas_pixels=pix,
                    canvases={str(k): v for k, v in sorted(shapes.items())},
                    estimated_seconds=round(pix / rate, 1))
    naive_ref = sum(len(r["pairs"]) for r in results.values())
    naive_model = sum(len(r["pairs"]) * len(routes.get(ref, ())) for ref, r in results.items())
    sharing = collections.Counter(len(p["models"]) for p in pairs.values() if p["in_scope"])
    summary = dict(
        catalog_sha256=CATALOG_SHA, models=len(ids), resources=len(results),
        frames=sum(r["frames"] for r in results.values()), slots=sum(r["slots"] for r in results.values()),
        distinct_vanilla_frames=len(v2h), distinct_vanilla_index_frames=len(i2h), distinct_hd_frames=len(h2v),
        hd_frames_merging_rgb_only_vanilla_variants=len(rgb_only),
        identical_bam_groups=dict(groups=len(h_multi), resources=sum(map(len, h_multi)),
                                  extra_copies=sum(len(g) - 1 for g in h_multi)),
        pairs_per_model_naive=naive_model, pairs_per_resref_naive=naive_ref, unique_pairs=len(pairs),
        all_scope=agg(lambda p: True), in_scope=agg(lambda p: p["in_scope"]),
        done_by_6110=agg(lambda p: p["in_scope"] and p["done"]),
        remaining=agg(lambda p: p["in_scope"] and not p["done"]),
        excluded_only=agg(lambda p: not p["in_scope"]),
        model_sharing_in_scope={str(k): v for k, v in sorted(sharing.items())},
        throughput_6110_canvas_pixels_per_s=round(rate), seconds=round(time.perf_counter() - t0, 1))
    check_report = dict(counters=dict(checks), global_issues=global_issues,
                        identical_bam_groups=h_multi, vanilla_vs_hd_groups_equal=v_multi == h_multi,
                        sources=dict(game=str(game), plan_db=str(PLAN_DB.relative_to(ROOT)),
                                     authority=str(AUTHORITY.relative_to(ROOT)), catalog=CATALOG_SHA))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    (OUT / "checks.json").write_text(json.dumps(check_report, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(dict(checks=dict(checks), global_issues=len(global_issues)), indent=1))
    print(json.dumps({k: v for k, v in summary.items() if k not in ("all_scope",)}, indent=1))


if __name__ == "__main__":
    main()
