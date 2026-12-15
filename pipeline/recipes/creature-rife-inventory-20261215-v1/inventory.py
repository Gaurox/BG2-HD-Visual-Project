"""Read-only inventory of the non-Character creature sprites for RIFE 30 fps (no inference, nothing written to the game).

Sources cross-checked per resref:
  1. active Steam dev catalog and its installed native shards (xBR x2, V10);
  2. vanilla BAM read from the game (override, then chitin.key/BIF), strict decoder palette_oracle.read_bam_p8;
  3. BAM decoding palette used by recipe G (creature_interp_30fps.Palettes: xBR index, then source plan).

Pair rules = recipe G (creature_interp_30fps.interpolate_animation): cycles of >= 2 frames, no empty native frame,
not only placeholder frames; closure only for Icewind WK/SC/SD/TW. Pair identity = (palette, profile, HD frame key
left, HD frame key right); identical HD frames are never computed (RGB reused).

Run from the project root:  py -3.11 -B pipeline/recipes/creature-rife-inventory-20261215-v1/inventory.py
"""
from __future__ import annotations

import collections
import concurrent.futures
import csv
import hashlib
import json
import sqlite3
import struct
import sys
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "pipeline/scripts")]

import palette_compact_registry as compact  # noqa: E402
import palette_oracle  # noqa: E402
import palette_partner_registry as leaves  # noqa: E402
import run_creature_sprite_x2 as registry  # noqa: E402
from workspace_paths import get_path  # noqa: E402

OUT = ROOT / ".work/creature-rife-inventory-20261215-v1"
XBR_INDEX = ROOT / "output/creatures-xbr2-sans-q3m-20261207-v1/index.sqlite"
SOURCE_PLAN = ROOT / "sprite/index/q3m-source-work-plan.json"
CHAR_SUMMARY = ROOT / "docs/measurements/sprite-rife-characters-pack-plan-20261215-v1/summary.json"
CSV_ANIMATIONS = ROOT / "sprite/index/sprite_animations.csv"
BAM_TYPE = 0x03E8
NONE, MARKER = 0xFFFF, 0xF30F
ICEWIND_OWNER, ICEWIND_LOOPING = 2, {"WK", "SC", "SD", "TW"}
MULTIPART_OWNERS = {4: "monster_quadrant", 5: "multi_new"}
RESERVED = {"0x7F3B": "Solar FINSOL01, traitement spécial réservé", "0x7F3C": "Deva DEVAEVIL, traitement spécial réservé"}


def file_info(raw):
    return hashlib.sha256(raw).hexdigest().upper(), zlib.crc32(raw), len(raw)


def engine_size(a, b):
    def bounds(g):
        return (-2 * g[2], -2 * g[3], 2 * (g[0] - g[2]), 2 * (g[1] - g[3]))
    l, t, r, d = bounds(a)
    ll, tt, rr, dd = bounds(b)
    w = max(128, ((max(r, rr) - min(l, ll) + 48 + 63) // 64) * 64)
    h = max(128, ((max(d, dd) - min(t, tt) + 48 + 63) // 64) * 64)
    size = max(w, h)
    return 384 if size == 320 else size


def analyse(task):
    """Worker: one installed shard; vanilla BAMs of its resources are passed raw."""
    shard_path, expected, owner, vanilla = task
    raw = Path(shard_path).read_bytes()
    issues = collections.Counter()
    if file_info(raw) != expected:
        issues["shard_differs_from_catalog"] += 1
    try:
        v7 = compact.expand(raw) if raw.startswith(compact.MAGIC) else raw
        with tempfile.TemporaryDirectory() as tmp:
            leaf = Path(tmp) / "leaf.registry"
            leaf.write_bytes(v7)
            info = leaves.inspect(leaf, include_frames=True)
    except ValueError as exc:  # leaf format recipe G cannot read (e.g. Q3M V6/V8 SDF): reported, not planned
        version = None
        if raw.startswith(compact.MAGIC):
            try:
                meta, _ = compact.expand_metadata(raw)
                version = struct.unpack_from("<8sI", meta, 0)[1]
            except Exception:
                pass
        else:
            version = struct.unpack_from("<8sI", raw, 0)[1]
        return dict(shard=Path(shard_path).name, issues=dict(issues), unreadable=f"leaf V{version}: {exc}",
                    resources=[])
    out = []
    for res in info["resources"]:
        ref = res["resref"]
        profile = res["profile"]
        cycles = [list(map(int, c)) for c in res["cycles"]]
        interp = bool(cycles) and len(cycles[-1]) == 3 and cycles[-1][:2] == [NONE, MARKER]
        nc = cycles[-1][2] if interp else len(cycles)
        native = cycles[:nc]
        frames = res["frames"]
        n_native = len(frames) if not interp else (max((v for c in native for v in c), default=-1) + 1)
        geo = [tuple(int(x) for x in f["geometry"][:4]) for f in frames]
        hkeys = [hashlib.sha256(np.asarray(f["geometry"][:4], np.int32).tobytes() + f["I"].tobytes() +
                                f["F"].tobytes()).digest()[:16] for f in frames]
        fraction = any(f["F"].any() for f in frames)
        prof_sig = hashlib.sha256(np.asarray(profile.table).tobytes() + bytes([int(profile.kind), fraction])).digest()[:8]
        # vanilla cross-check
        vkeys = []
        bam = None
        raw_bam = vanilla.get(ref)
        if raw_bam is None:
            issues["vanilla_missing"] += 1
        else:
            try:
                bam = palette_oracle.read_bam_p8(raw_bam)
            except ValueError as exc:  # strict decoder refuses some vanilla BAMs the engine tolerates
                issues[f"vanilla_strict_decode_refused: {exc}"] += 1
                bam = None
        if bam is not None:
            vcycles = [c["frame_indices"] for c in bam["cycles"]]
            if vcycles != native:
                issues["hd_cycles_differ_from_vanilla"] += 1
            if len(bam["frames"]) != n_native:
                issues["hd_frame_count_differs"] += 1
            src = res["source_sha256"].lower()
            if src not in (hashlib.sha256(raw_bam).hexdigest(), hashlib.sha256(bam["canonical"]).hexdigest()):
                issues["hd_source_identity_not_vanilla"] += 1
            rgb = bam["palette_rgb"]
            for k, f in enumerate(bam["frames"]):
                idx = f["indices"]
                used = np.unique(idx)
                g = (f["width"], f["height"], f["center_x"], f["center_y"])
                vkeys.append(hashlib.sha256(np.asarray(g, np.int32).tobytes() + idx.tobytes() + used.tobytes() +
                                            rgb[used].tobytes()).digest()[:16])
                if k < len(geo) and f["width"] and f["height"] and geo[k] != g:
                    issues["hd_geometry_differs_from_vanilla"] += 1
        loop = owner == ICEWIND_OWNER and ref[4:6] in ICEWIND_LOOPING
        pairs, slots_total, slots_pair, skipped = {}, 0, 0, collections.Counter()
        for c, cy in enumerate(native):
            slots_total += len(cy)
            if len(cy) < 2 and not (loop and cy):
                skipped["single_frame_cycle"] += 1
                continue
            if any(i >= len(geo) for i in cy):  # vanilla cycle pointing past the frame table, kept native
                skipped["cycle_references_missing_frame"] += 1
                continue
            g = [geo[i] for i in cy]
            if any(x[0] == 0 or x[1] == 0 for x in g):
                skipped["empty_native_frame"] += 1
                continue
            if all(x[0] * x[1] <= 4 for x in g):
                skipped["placeholder_cycle"] += 1
                continue
            following = cy[1:] + cy[:1] if loop else cy[1:]
            for s, (i, j) in enumerate(zip(cy, following)):
                slots_pair += 1
                if hkeys[i] == hkeys[j]:
                    skipped["identical_frames"] += 1
                    continue
                key = (hkeys[i], hkeys[j])
                if key not in pairs:
                    vp = (vkeys[i], vkeys[j]) if vkeys and max(i, j) < len(vkeys) else None
                    pairs[key] = [engine_size(geo[i], geo[j]), 0, vp]
                pairs[key][1] += 1
        out.append(dict(ref=ref, source_sha256=res["source_sha256"], kind=int(profile.kind), fraction=fraction,
                        prof_sig=prof_sig, interpolated=interp, native_frames=n_native, frames=len(frames),
                        native_cycles=nc, slots=slots_total, pair_slots=slots_pair, loop=loop,
                        skipped=dict(skipped), index_bytes=int(sum(f["I"].size for f in frames[:n_native])),
                        vkeys=vkeys, hkeys=hkeys[:n_native],
                        pairs=[(k[0], k[1], v[0], v[1], v[2]) for k, v in pairs.items()]))
    return dict(shard=Path(shard_path).name, issues=dict(issues), resources=out)


def owner_names():
    names = collections.defaultdict(collections.Counter)
    with CSV_ANIMATIONS.open(encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            names[row["animation_id"].upper().replace("0X", "0x")][row["runtime_profile"] or row["animation_type"]] += 1
    return names


def main():
    t0 = time.perf_counter()
    OUT.mkdir(parents=True, exist_ok=True)
    game = Path(get_path("bg2ee_game_root", required=True))
    cat_path = game / "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
    cat_sha = hashlib.sha256(cat_path.read_bytes()).hexdigest().upper()
    cat = registry.read_sealed_catalog_index(cat_path, cat_sha)
    owners = {a["animation_id"]: a["owner"] for a in cat["animations"]}
    names = owner_names()
    animations = sorted(a for a, o in owners.items() if o != 1)
    char_shards = {r["shard_index"] for r in cat["directory"] if owners[r["animation_id"]] == 1}
    routes = collections.defaultdict(list)  # shard -> [(animation, resref)]
    for r in cat["directory"]:
        if owners[r["animation_id"]] != 1:
            routes[r["shard_index"]].append((r["animation_id"], r["resref"]))
    # Vanilla BAMs
    key = registry.KeyIndex(game)
    bams = key.resource_map(BAM_TYPE)
    refs = sorted({ref for v in routes.values() for _, ref in v})
    global_issues = []
    by_bif = collections.defaultdict(list)
    for ref in refs:
        if (game / "override" / f"{ref}.bam").exists():
            by_bif["override"].append(ref)
        elif ref in bams:
            by_bif[key.bifs[(bams[ref][2] >> 20) & 0xFFF]].append(ref)
        else:
            global_issues.append(dict(kind="vanilla_missing", ref=ref))
    vanilla = {}
    for bif, members in by_bif.items():
        for ref in members:
            vanilla[ref] = ((game / "override" / f"{ref}.bam").read_bytes() if bif == "override"
                            else key.resolve(bams[ref])[0])
        key._bif_cache.clear()
    results = {}
    with concurrent.futures.ProcessPoolExecutor(max_workers=16) as pool:
        futs = {}
        for si, members in routes.items():
            s = cat["shards"][si]
            own = {owners[a] for a, _ in members}
            task = (str(game / s["registry"]), (s["sha256"], s["crc32"], s["registry_bytes"]), min(own),
                    {ref: vanilla[ref] for _, ref in members if ref in vanilla})
            futs[pool.submit(analyse, task)] = si
        for n, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            results[futs[fut]] = fut.result()
            if n % 250 == 0:
                print(f"{n}/{len(futs)} shards · {time.perf_counter() - t0:.0f} s", flush=True)
    # Palettes (recipe G decoding palette) and pair merge
    xbr = sqlite3.connect(f"file:{XBR_INDEX.as_posix()}?mode=ro", uri=True)
    src_db = sqlite3.connect(f"file:{(ROOT / json.loads(SOURCE_PLAN.read_text(encoding='utf-8'))['path']).as_posix()}?mode=ro", uri=True)

    def palette_sig(ref, sha):
        q = "SELECT canonical_sha256, palette_bgra FROM resources WHERE resref=?"
        rows = xbr.execute(q, (ref,)).fetchall() or src_db.execute(q, (ref,)).fetchall()
        rows = [r for r in rows if r[0].lower() == sha.lower()] or rows
        if not rows:
            return None, "no_palette"
        if len({r[1] for r in rows}) != 1:
            return None, "ambiguous_palette"
        return hashlib.sha256(rows[0][1]).digest()[:8], None

    checks = collections.Counter()
    pairs = {}
    per_anim = collections.defaultdict(lambda: dict(resources=0, shards=set(), native_frames=0, slots=0,
                                                    pair_slots=0, interpolated=0, refs_pairs=0, shared_with_char=0,
                                                    palette_issues=0, max_frames=0, max_index_bytes=0,
                                                    sheet_warnings=0))
    res_rows = []
    v2h, h2v = {}, {}
    unreadable = collections.Counter()
    for si, row in results.items():
        checks.update(row["issues"])
        if row.get("unreadable"):
            fmt = row["unreadable"].split(":")[0]
            for a, _ in routes[si]:
                per_anim[a]["unreadable_" + fmt] = per_anim[a].get("unreadable_" + fmt, 0) + 1
                unreadable[(a, fmt)] += 1
        for res in row["resources"]:
            # kind 1 (Character Q3M) decodes with the shared REF fit palette, as in recipe G
            psig, perr = ((b"character", None) if res["kind"] == 1
                          else palette_sig(res["ref"], res["source_sha256"]))
            if perr:
                checks[perr] += 1
            for v, h in zip(res["vkeys"], res["hkeys"]):
                if v2h.setdefault(v, h) != h:
                    checks["vanilla_frame_maps_to_two_hd_frames"] += 1
                if h2v.setdefault(h, v) != v:
                    checks["hd_frame_shared_by_vanilla_frames_differing_in_rgb"] += 1
            anims = sorted({a for a, r in routes[si] if r == res["ref"]})
            group = "interpolated" if res["interpolated"] else None
            for a in anims:
                d = per_anim[a]
                d["resources"] += 1; d["shards"].add(si); d["native_frames"] += res["native_frames"]
                d["slots"] += res["slots"]; d["pair_slots"] += res["pair_slots"]
                d["interpolated"] += res["interpolated"]; d["refs_pairs"] += len(res["pairs"])
                d["shared_with_char"] += si in char_shards; d["palette_issues"] += bool(perr)
                d["max_frames"] = max(d["max_frames"], res["native_frames"] + len(res["pairs"]))
                d["max_index_bytes"] = max(d["max_index_bytes"], res["index_bytes"])
            res_rows.append(dict(ref=res["ref"], shard=si, animations=anims, kind=res["kind"], fraction=res["fraction"],
                                 interpolated=res["interpolated"], native_frames=res["native_frames"],
                                 slots=res["slots"], pair_slots=res["pair_slots"], loop=res["loop"],
                                 ref_pairs=len(res["pairs"]), skipped=res["skipped"], palette=perr or "ok",
                                 shared_with_character=si in char_shards))
            for hl, hr, size, slots, vp in res["pairs"]:
                pk = (psig, res["prof_sig"], hl, hr)
                p = pairs.get(pk)
                if p is None:
                    p = pairs[pk] = dict(size=size, slots=0, refs=set(), anims=set(), owners=set(), done=False, vp=vp)
                p["slots"] += slots; p["refs"].add(res["ref"]); p["anims"].update(anims)
                p["owners"].update(owners[a] for a in anims); p["done"] |= res["interpolated"]
    char = json.loads(CHAR_SUMMARY.read_text(encoding="utf-8"))
    rate = char["throughput_6110_canvas_pixels_per_s"]

    def status(anim):
        o = owners[anim]
        if anim in RESERVED:
            return "reserve"
        if o in MULTIPART_OWNERS:
            return "multipart"
        d = per_anim[anim]
        if any(k.startswith("unreadable_") for k in d):
            return "format_non_lu"
        if d["resources"] and d["interpolated"] == d["resources"]:
            return "fait"
        return "a_faire"
    for p in pairs.values():
        sts = {status(a) for a in p["anims"]}
        p["status"] = ("fait" if p["done"] or "fait" in sts else "a_faire" if "a_faire" in sts
                       else "multipart" if "multipart" in sts else "reserve")

    def agg(sel):
        rows = [p for p in pairs.values() if sel(p)]
        pix = sum(p["size"] ** 2 for p in rows)
        return dict(pairs=len(rows), slots=sum(p["slots"] for p in rows), canvas_pixels=pix,
                    canvases={str(k): v for k, v in sorted(collections.Counter(p["size"] for p in rows).items())},
                    estimated_gpu_seconds=round(pix / rate, 1))
    anim_rows = []
    for a in animations:
        d = per_anim[a]
        mine = [p for p in pairs.values() if a in p["anims"]]
        first = [p for p in mine if min(p["anims"]) == a]
        anim_rows.append(dict(animation=a, owner=owners[a], profile=",".join(names[a]) if a in names else "",
                              status=status(a), resources=d["resources"], shards=len(d["shards"]),
                              native_frames=d["native_frames"], slots=d["slots"], pair_slots=d["pair_slots"],
                              unique_pairs=len(mine), first_owner_pairs=len(first),
                              shards_shared_with_character=d["shared_with_char"], palette_issues=d["palette_issues"],
                              max_sheet_frames_after=d["max_frames"],
                              unreadable={k[11:]: v for k, v in d.items() if k.startswith("unreadable_")}))
    by_owner = collections.defaultdict(lambda: collections.Counter())
    for r in anim_rows:
        c = by_owner[r["owner"]]
        c["animations"] += 1; c[r["status"]] += 1; c["native_frames"] += r["native_frames"]
        c["first_owner_pairs"] += r["first_owner_pairs"]
    vpairs = {p["vp"] for p in pairs.values() if p["vp"]}
    summary = dict(
        catalog_sha256=cat_sha, animations=len(animations), shards=len(results), resources=len(res_rows),
        native_frames=sum(r["native_frames"] for r in res_rows), slots=sum(r["slots"] for r in res_rows),
        distinct_hd_frames=len(h2v), distinct_vanilla_frames=len(v2h),
        pairs_per_resref_naive=sum(r["ref_pairs"] for r in res_rows), unique_pairs=len(pairs),
        unique_vanilla_pairs=len(vpairs),
        status_animations=dict(collections.Counter(r["status"] for r in anim_rows)),
        a_faire=agg(lambda p: p["status"] == "a_faire"), fait=agg(lambda p: p["status"] == "fait"),
        multipart=agg(lambda p: p["status"] == "multipart"), reserve=agg(lambda p: p["status"] == "reserve"),
        by_owner={str(k): dict(v) for k, v in sorted(by_owner.items())},
        throughput_canvas_pixels_per_s=rate, seconds=round(time.perf_counter() - t0, 1))
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    (OUT / "checks.json").write_text(json.dumps(dict(counters=dict(checks), global_issues=global_issues,
                                                     reserved=RESERVED, multipart_owners=MULTIPART_OWNERS),
                                                indent=1) + "\n", encoding="utf-8")
    (OUT / "animations.json").write_text(json.dumps(anim_rows, indent=1) + "\n", encoding="utf-8")
    (OUT / "resources.json").write_text(json.dumps(res_rows, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(dict(checks=dict(checks), global_issues=len(global_issues)), indent=1))
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
