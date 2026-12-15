"""RIFE 30 fps for the spatially split creatures (owners 4 monster_quadrant and 5 multi_new), recipe G on the
assembled sprite.

Each native group (selection multipart_groups: 4 quadrant parts, 9 MonsterMulti parts, 4 MultiNew parts) is drawn by
the engine as separate cells sharing one origin. For every cycle slot the parts are assembled on one canvas (each
part at its own centre, painter order = native part order, RGB filled by nearest opaque AFTER assembly, as the Q3m
contextual seams contract), RIFE computes one midpoint, and every part takes recipe G's finish cropped to its own
left native rectangle: no seam can open between parts. Same rules as the monster pack: pair canvas = union of all
parts of both slots + 48, multiple of 64; identical slots get nothing; 2-slot holds become 1/4, 1/2 (native copy,
written before the table frames), 3/4, applied to a group only when every part has all three frames.
The runtime phase is per cell: all parts of one creature change slot on the same frame, so they switch together.

Phases (project root):
  $env:PYTHONPATH=".work/rife-trt-20261214-deps;pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1"
  py -3.11 -B pipeline/recipes/creature-rife-multipart-20261215-v1/produce.py plan|pairs|sheets|catalog|status
Options: --run DIR, --animations 0x.. (default: the 17 animations of owners 4 and 5), --limit N (pairs: groups).
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import hashlib
import importlib.util
import json
import pickle
import sqlite3
import sys
import tempfile
import time
import os
from pathlib import Path

# One BLAS thread per Python thread: multithreaded OpenBLAS called from the finish pool deadlocked (2026-12-15).
for _v in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "monster_pack", ROOT / "pipeline/recipes/creature-rife-monster-pack-20261215-v1/produce.py")
mp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mp)
recipe, registry, leaves, compact = mp.recipe, mp.registry, mp.leaves, mp.compact
from workspace_paths import get_path  # noqa: E402

RUN_DEFAULT = ROOT / ".work/creature-rife-multipart-20261215-v1"
CATALOG_SHA = "96339626EE094C0B684848F284D23BBFCF21040F228D8A96A00DE356B06FBD7B"
SELECTIONS = [ROOT / "docs/measurements/q3m-monster-quadrant-seam-fixed-x2-20261004-v1/selection.json",
              ROOT / "docs/measurements/q3m-multi-new-full-x2-20261005-v1/selection.json"]
NONE, MARKER = recipe.NONE, recipe.MARKER
PREFIX = "iee-assets/creature-sprites/"


def union_size(geos):
    b = [mp.bounds(g) for g in geos if g[0] * g[1]]
    x0, y0 = min(v[0] for v in b), min(v[1] for v in b)
    x1, y1 = max(v[2] for v in b), max(v[3] for v in b)
    w = max(128, ((x1 - x0 + 48 + 63) // 64) * 64)
    h = max(128, ((y1 - y0 + 48 + 63) // 64) * 64)
    size = max(w, h)
    size = 384 if size == 320 else size
    if size > 768:  # assembled dragons: fewer TensorRT engines (multiples of 128)
        size = -(-size // 128) * 128
    ox = ((size - (x1 - x0)) // 2 - x0) // 2 * 2
    oy = ((size - (y1 - y0)) // 2 - y0) // 2 * 2
    return size, ox, oy


def finish_group(L, R, rgb, parts, ox, oy, t=0.5):
    """Recipe G finish (monster pack mp.finish) once per pair on the assembled canvas, then one crop per part.

    Identical to calling mp.finish for every part (same side choice, body SDF, KD-tree colours, crop into the
    part's left rectangle), but computed on the bounding box of the opaque pixels and once per candidate set.
    parts: [(cands, left_frame, profile)]."""
    op = (L[..., 3] > 0) | (R[..., 3] > 0)
    if not op.any():
        return [None] * len(parts)
    ys, xs = np.nonzero(op)
    y0, x0 = max(0, ys.min() - 2), max(0, xs.min() - 2)
    y1, x1 = min(op.shape[0], ys.max() + 3), min(op.shape[1], xs.max() + 3)
    L, R, rgb, m = L[y0:y1, x0:x1], R[y0:y1, x0:x1], rgb[y0:y1, x0:x1], op[y0:y1, x0:x1]
    lab = recipe.to_oklab(rgb[m])
    eL = np.sqrt(((lab - recipe.to_oklab(L[..., :3][m])) ** 2).sum(-1)).mean()
    eR = np.sqrt(((lab - recipe.to_oklab(R[..., :3][m])) ** 2).sum(-1)).mean()
    side = R if eR < eL else L
    bL, bR = L[..., 3] == 255, R[..., 3] == 255
    body = (((1 - t) * recipe.sdf(bL) + t * recipe.sdf(bR)) < 0) if (bL.any() or bR.any()) else bL
    shadow = (side[..., 3] == 127) & ~body
    body_lab = recipe.to_oklab(rgb[body]) if body.any() else None
    painted, out = {}, []
    for cands, left, profile in parts:
        if id(cands) not in painted:
            Icand, Ccand, tree = cands
            Ip = np.zeros(L.shape[:2], np.uint8)
            Cp = np.zeros_like(Ip)
            Ip[shadow] = 1
            if body_lab is not None:
                _, nn = tree.query(body_lab)
                Ip[body] = Icand[nn]
                Cp[body] = Ccand[nn]
            painted[id(cands)] = (Ip, Cp)
        Ip, Cp = painted[id(cands)]
        new, _, _ = recipe.frame_from_canvas(Ip, Cp, left, ox - x0, oy - y0, profile)
        out.append(new)
    return out


def read_part(task):
    path, expected = task
    res = mp.read_shard(path, expected)
    return dict(resref=res["resref"], source_sha256=res["source_sha256"], kind=int(res["profile"].kind),
                identity=res["profile"].identity, frames=len(res["frames"]),
                cycles=res["cycles"], keys=[mp.frame_key(f) for f in res["frames"]],
                geometry=[tuple(int(x) for x in f["geometry"][:4]) for f in res["frames"]],
                fraction=any(f["F"].any() for f in res["frames"]),
                marker=bool(res["cycles"] and len(res["cycles"][-1]) == 3 and res["cycles"][-1][:2] == [NONE, MARKER]))


class Run:
    def __init__(self, args):
        self.args = args
        self.dir = Path(args.run)
        self.dir.mkdir(parents=True, exist_ok=True)
        game = Path(get_path("bg2ee_game_root", required=True))
        self.shards_dir = game / PREFIX
        self.catalog_path = self.shards_dir / "CreatureSprites-XN.catalog"

    def plan_db(self):
        db = sqlite3.connect(self.dir / "plan.sqlite")
        return db

    def cache_db(self):
        db = sqlite3.connect(self.dir / "pair-cache.sqlite")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE IF NOT EXISTS results(key BLOB, part INTEGER, frame BLOB, PRIMARY KEY(key, part)) "
                   "WITHOUT ROWID")
        return db

    def catalog(self, sha=None):
        sha = sha or json.loads(self.plan_db().execute("SELECT value FROM meta WHERE key='catalog_sha256'")
                                .fetchone()[0])
        return registry.read_sealed_catalog_index(self.catalog_path, sha)

    # --- plan ------------------------------------------------------------------------------------------------
    def plan(self):
        start = time.perf_counter()
        cat_sha = hashlib.sha256(self.catalog_path.read_bytes()).hexdigest().upper()
        if cat_sha != CATALOG_SHA:
            raise SystemExit(f"installed catalog {cat_sha[:16]} is not {CATALOG_SHA[:16]}")
        cat = registry.read_sealed_catalog_index(self.catalog_path, cat_sha)
        route = {(r["animation_id"], r["resref"]): r["shard_index"] for r in cat["directory"]}
        wanted = set(self.args.animations or [])
        groups, seen = [], {}
        for sel in SELECTIONS:
            for w in json.loads(sel.read_text(encoding="utf-8-sig"))["witnesses"]:
                if wanted and w["animation_id"] not in wanted:
                    continue
                for refs in w["multipart_groups"]:
                    shards = tuple(route[(w["animation_id"], r)] for r in refs)
                    if shards in seen:
                        groups[seen[shards]]["animations"].append(w["animation_id"])
                        continue
                    seen[shards] = len(groups)
                    groups.append(dict(refs=list(refs), shards=list(shards), animations=[w["animation_id"]]))
        needed = sorted({s for g in groups for s in g["shards"]})
        tasks = {si: (str(self.shards_dir / Path(cat["shards"][si]["registry"]).name),
                      (cat["shards"][si]["sha256"], cat["shards"][si]["crc32"], cat["shards"][si]["registry_bytes"]))
                 for si in needed}
        with concurrent.futures.ProcessPoolExecutor(max_workers=16) as pool:
            parts = dict(zip(needed, pool.map(read_part, [tasks[si] for si in needed])))
        assert not any(p["marker"] for p in parts.values()), "a multipart shard already carries 30 fps tables"
        db = self.plan_db()
        db.executescript("""
        DROP TABLE IF EXISTS meta; DROP TABLE IF EXISTS groups; DROP TABLE IF EXISTS pairs;
        DROP TABLE IF EXISTS slots; DROP TABLE IF EXISTS holds; DROP TABLE IF EXISTS shards;
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE groups(group_id INTEGER PRIMARY KEY, refs TEXT, shards TEXT, animations TEXT);
        CREATE TABLE shards(shard_index INTEGER PRIMARY KEY, resref TEXT, frames INTEGER, cycles TEXT);
        CREATE TABLE pairs(key BLOB PRIMARY KEY, size INTEGER, ox INTEGER, oy INTEGER, group_id INTEGER,
          left TEXT, right TEXT, slot_count INTEGER) WITHOUT ROWID;
        CREATE TABLE slots(group_id INTEGER, cycle INTEGER, slot INTEGER, key BLOB);
        CREATE TABLE holds(group_id INTEGER, cycle INTEGER, slot INTEGER, key BLOB);
        """)
        stats = collections.Counter()
        canvases = collections.Counter()
        owner_of_slot = {}
        palettes = recipe.Palettes()
        for gid, g in enumerate(groups):
            ps = [parts[si] for si in g["shards"]]
            style = hashlib.sha256(b"".join(
                palettes.get(p["resref"], p["source_sha256"], p["kind"]).tobytes() +
                p["identity"].encode() + bytes([p["fraction"]]) for p in ps)).digest()[:16]
            db.execute("INSERT INTO groups VALUES(?,?,?,?)", (gid, json.dumps(g["refs"]), json.dumps(g["shards"]),
                                                              json.dumps(g["animations"])))
            ncycles = min(len(p["cycles"]) for p in ps)
            if len({len(p["cycles"]) for p in ps}) > 1:
                stats["groups_with_unequal_cycle_counts"] += 1
            for c in range(ncycles):
                n = min(len(p["cycles"][c]) for p in ps)
                if len({len(p["cycles"][c]) for p in ps}) > 1:
                    stats["cycles_with_unequal_lengths"] += 1
                if n < 2:
                    continue
                tuples = []
                for s in range(n):
                    idx = tuple(p["cycles"][c][s] for p in ps)
                    if any(i >= p["frames"] for i, p in zip(idx, ps)):
                        tuples = None
                        break
                    tuples.append(idx)
                if tuples is None:
                    stats["cycle_references_missing_frame"] += 1
                    continue
                geo = [[p["geometry"][i] for i, p in zip(t, ps)] for t in tuples]
                if all(all(x[0] * x[1] <= 4 for x in gg) for gg in geo):
                    stats["empty_or_placeholder_cycle"] += 1
                    continue
                gk = [hashlib.sha256(b"".join(p["keys"][i] for i, p in zip(t, ps))).digest()[:16] for t in tuples]
                pair_rows = {}
                for s in range(n - 1):
                    if gk[s] == gk[s + 1]:
                        stats["identical_slots"] += 1
                        continue
                    key = style + gk[s] + gk[s + 1]
                    pair_rows[s] = key
                    size, ox, oy = union_size(geo[s] + geo[s + 1])
                    row = db.execute("SELECT slot_count FROM pairs WHERE key=?", (key,)).fetchone()
                    if row is None:
                        db.execute("INSERT INTO pairs VALUES(?,?,?,?,?,?,?,?)",
                                   (key, size, ox, oy, gid, json.dumps(tuples[s]), json.dumps(tuples[s + 1]), 1))
                        canvases[size] += 1
                    else:
                        db.execute("UPDATE pairs SET slot_count=slot_count+1 WHERE key=?", (key,))
                    db.execute("INSERT INTO slots VALUES(?,?,?,?)", (gid, c, s, key))
                    for si in g["shards"]:
                        prev = owner_of_slot.setdefault((si, c, s), key)
                        if prev != key:
                            raise SystemExit(f"shard {si} cycle {c} slot {s}: two different neighbourhoods")
                for s in range(n - 1):  # holds of exactly two slots F,F then G
                    if gk[s] != gk[s + 1] or s + 1 not in pair_rows or (s and gk[s - 1] == gk[s]):
                        continue
                    key = pair_rows[s + 1]
                    db.execute("INSERT INTO holds VALUES(?,?,?,?)", (gid, c, s, key))
                    stats["holds"] += 1
                    size, ox, oy, left, right = db.execute("SELECT size,ox,oy,left,right FROM pairs WHERE key=?",
                                                           (key,)).fetchone()
                    for q in (b"\x01", b"\x03"):
                        if db.execute("SELECT 1 FROM pairs WHERE key=?", (key + q,)).fetchone() is None:
                            db.execute("INSERT INTO pairs VALUES(?,?,?,?,?,?,?,?)",
                                       (key + q, size, ox, oy, gid, left, right, 1))
                            canvases[size] += 1
        for si, p in parts.items():
            db.execute("INSERT INTO shards VALUES(?,?,?,?)", (si, p["resref"], p["frames"], json.dumps(p["cycles"])))
        summary = dict(catalog_sha256=cat_sha, groups=len(groups), shards=len(parts),
                       animations=sorted({a for g in groups for a in g["animations"]}),
                       pairs=db.execute("SELECT count(*) FROM pairs").fetchone()[0],
                       slots=db.execute("SELECT count(*) FROM slots").fetchone()[0], **stats,
                       canvases=dict(sorted(canvases.items())), seconds=round(time.perf_counter() - start, 1))
        for k, v in summary.items():
            db.execute("INSERT INTO meta VALUES(?,?)", (k, json.dumps(v)))
        db.commit()
        (self.dir / "plan-summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=1))

    # --- pairs -----------------------------------------------------------------------------------------------
    def pairs(self):
        plan, cache = self.plan_db(), self.cache_db()
        cat = self.catalog()
        done = {k for (k,) in cache.execute("SELECT DISTINCT key FROM results")}
        todo = collections.defaultdict(list)
        for row in plan.execute("SELECT key,size,ox,oy,group_id,left,right FROM pairs ORDER BY group_id"):
            if row[0] not in done:
                todo[row[4]].append(row)
        order = sorted(todo)[:self.args.limit]
        print(f"{sum(len(todo[g]) for g in order)} paires à calculer sur {len(order)} groupes", flush=True)
        palettes = recipe.Palettes()
        engines, shard_cache, cand_cache = {}, {}, {}
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=12)
        stats = collections.Counter()
        start = time.perf_counter()

        def part_data(si):
            if si not in shard_cache:
                if len(shard_cache) > 64:
                    shard_cache.clear()
                s = cat["shards"][si]
                res = mp.read_shard(self.shards_dir / Path(s["registry"]).name,
                                    (s["sha256"], s["crc32"], s["registry_bytes"]))
                pal = palettes.get(res["resref"], res["source_sha256"], res["profile"].kind)
                fraction = any(f["F"].any() for f in res["frames"])
                ck = (pal.tobytes(), res["profile"].identity, fraction)
                if ck not in cand_cache:
                    cand_cache[ck] = recipe.candidates(res["profile"], pal, fraction)
                shard_cache[si] = (res, pal, cand_cache[ck])
            return shard_cache[si]
        try:
            for n, gid in enumerate(order, 1):
                shards = json.loads(plan.execute("SELECT shards FROM groups WHERE group_id=?", (gid,)).fetchone()[0])
                data = [part_data(si) for si in shards]
                assembled = {}

                def canvas(idx, d, ox, oy):
                    k = (tuple(idx), d, ox, oy)
                    if k not in assembled:
                        can = np.zeros((d, d, 4), np.uint8)
                        for (res, pal, _), i in zip(data, idx):
                            f = res["frames"][i]
                            w, h, cx, cy, _ = f["geometry"]
                            if not w * h:
                                continue
                            px, py = ox - 2 * cx, oy - 2 * cy
                            assert px >= 0 and py >= 0 and px + 2 * w <= d and py + 2 * h <= d, (gid, idx)
                            dec = res["profile"].decode(f["I"], f["F"], pal)
                            region = can[py:py + 2 * h, px:px + 2 * w]
                            op = dec[..., 3] > 0
                            region[op] = dec[op]
                        op = can[..., 3] > 0
                        rgb = can[..., :3]
                        if op.any():
                            ii = recipe.ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
                            rgb = rgb[ii[0], ii[1]]
                        if len(assembled) > 64:
                            assembled.clear()
                        assembled[k] = (can, np.ascontiguousarray(rgb))
                    return assembled[k]
                tasks = []
                for key, size, ox, oy, _, left, right in todo[gid]:
                    li, ri = json.loads(left), json.loads(right)
                    L, Lrgb = canvas(li, size, ox, oy)
                    R, Rrgb = canvas(ri, size, ox, oy)
                    if size not in engines:
                        engines[size] = mp.Midpoint(mp.Run.engine(None, size))
                    mid = engines[size](Lrgb, Rrgb)
                    t = 0.5
                    if len(key) == 49:
                        t = key[48] / 4
                        mid = engines[size](Lrgb, mid) if key[48] == 1 else engines[size](mid, Rrgb)
                    tasks.append((key, pool.submit(finish_group, L, R, mid,
                                                   [(cands, res["frames"][i], res["profile"])
                                                    for (res, _, cands), i in zip(data, li)], ox, oy, t)))
                    stats["canvas_pixels"] += size * size
                    stats["pairs"] += 1
                rows = []
                for key, task in tasks:
                    for part, frame in enumerate(task.result()):
                        stats["part_frames" if frame is not None else "part_empty"] += 1
                        rows.append((key, part, None if frame is None else pickle.dumps(frame, protocol=5)))
                cache.executemany("INSERT OR REPLACE INTO results VALUES(?,?,?)", rows)
                cache.commit()
                if n % 10 == 0 or n == len(order):
                    print(f"{n}/{len(order)} groupes · {stats['pairs']} paires · {time.perf_counter() - start:.1f} s",
                          flush=True)
        finally:
            pool.shutdown()
            with (self.dir / "timing.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(dict(phase="pairs", groups=len(order), **stats,
                                        seconds=round(time.perf_counter() - start, 3))) + "\n")

    # --- sheets ----------------------------------------------------------------------------------------------
    def sheets(self):
        plan, cache = self.plan_db(), self.cache_db()
        cat = self.catalog()
        (self.dir / "shards").mkdir(exist_ok=True)
        (self.dir / "per-shard").mkdir(exist_ok=True)
        groups = {gid: (json.loads(sh), json.loads(an)) for gid, sh, an in
                  plan.execute("SELECT group_id,shards,animations FROM groups")}
        per_shard = collections.defaultdict(lambda: dict(slots={}, holds=[]))
        for gid, c, s, key in plan.execute("SELECT group_id,cycle,slot,key FROM slots"):
            for part, si in enumerate(groups[gid][0]):
                per_shard[si]["slots"][(c, s)] = (key, part)
        stats = collections.Counter()
        hold_parts = {}
        for gid, c, s, key in plan.execute("SELECT group_id,cycle,slot,key FROM holds ORDER BY group_id,cycle,slot"):
            shards = groups[gid][0]
            rows = {}
            ok = True
            for part in range(len(shards)):
                got = [cache.execute("SELECT frame FROM results WHERE key=? AND part=?", (k, part)).fetchone()
                       for k in (key, key + b"\x01", key + b"\x03")]
                if any(r is None or r[0] is None for r in got):
                    ok = False
                    break
                rows[part] = [r[0] for r in got]
            if not ok:
                stats["holds_skipped_part_without_frame"] += 1
                continue
            for part, si in enumerate(shards):
                per_shard[si]["holds"].append((c, s, rows[part]))
            stats["holds_applied"] += 1
        pending = plan.execute("SELECT count(*) FROM pairs").fetchone()[0] - \
            cache.execute("SELECT count(DISTINCT key) FROM results").fetchone()[0]
        if pending:
            raise SystemExit(f"{pending} pairs not computed yet: run pairs first")
        start = time.perf_counter()
        for si in sorted(per_shard):
            report = self.dir / "per-shard" / f"{si:05d}.json"
            if report.exists():
                stats["already_written"] += 1
                continue
            s = cat["shards"][si]
            res = mp.read_shard(self.shards_dir / Path(s["registry"]).name, (s["sha256"], s["crc32"], s["registry_bytes"]))
            frames, cycles = list(res["frames"]), [list(cy) for cy in res["cycles"]]
            nf, nc = len(frames), len(cycles)
            table = [[NONE] * len(cy) for cy in cycles]
            hold_slot = {}
            for c, s_, (mid, q1, q3) in per_shard[si]["holds"]:
                cycles[c][s_ + 1] = len(frames)
                frames.append(pickle.loads(mid))
                hold_slot[(c, s_)], hold_slot[(c, s_ + 1)] = q1, q3
            index_of, missing = {}, 0
            for (c, s_), (key, part) in sorted(per_shard[si]["slots"].items()):
                if (c, s_) in hold_slot:
                    continue
                if (key, part) not in index_of:
                    row = cache.execute("SELECT frame FROM results WHERE key=? AND part=?", (key, part)).fetchone()
                    if row is None:
                        missing += 1
                        continue
                    index_of[(key, part)] = NONE if row[0] is None else len(frames)
                    if row[0] is not None:
                        frames.append(pickle.loads(row[0]))
                table[c][s_] = index_of[(key, part)]
            if missing:
                raise SystemExit(f"shard {si}: {missing} pair results missing, run pairs first")
            for (c, s_), blob in sorted(hold_slot.items()):
                table[c][s_] = len(frames)
                frames.append(pickle.loads(blob))
            added = len(frames) - nf
            output = None
            if added:
                with tempfile.TemporaryDirectory() as tmp:
                    leaf = Path(tmp) / "leaf.registry"
                    info = leaves.write(leaf, [dict(resref=res["resref"], source_sha256=res["source_sha256"],
                                                    frames=frames, cycles=cycles + table + [[NONE, MARKER, nc]])],
                                        res["profile"])
                    blob = compact.compact(leaf.read_bytes())
                sha, crc, size = recipe.file_info(blob)
                path = self.dir / "shards" / registry.catalog_shard_filename(sha)
                if not path.exists():
                    path.with_suffix(".tmp").write_bytes(blob)
                    path.with_suffix(".tmp").replace(path)
                output = dict(sha256=sha, crc32=crc, registry_bytes=size, frame_count=info["frame_count"],
                              index_bytes=info["index_bytes"], registry=path.name,
                              size_warnings=registry.sheet_size_warnings(info["frame_count"], info["index_bytes"]))
                models = sorted({a for g in groups.values() if si in g[0] for a in g[1]})
                with (self.dir / "per-shard" / f"{si:05d}.oracle").open("w", encoding="ascii", newline="\n") as f:
                    for model in models:
                        for c, cy in enumerate(cycles):
                            for k, native in enumerate(cy):
                                if native >= len(frames):
                                    continue
                                m = table[c][k]
                                f.write(f"{model.removeprefix('0x')} {res['resref']} {c} {k} {native} "
                                        f"{m if m != NONE else -1}\n")
            stats["written" if added else "no_frame_added"] += 1
            report.write_text(json.dumps(dict(shard_index=si, ref=res["resref"], native_frames=nf, frames_added=added,
                                              interpolated_slots=sum(m != NONE for t in table for m in t),
                                              holds=len(per_shard[si]["holds"]), native_sha256=s["sha256"],
                                              output=output), indent=1) + "\n", encoding="utf-8")
        with (self.dir / "timing.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(dict(phase="sheets", **stats, seconds=round(time.perf_counter() - start, 3))) + "\n")
        print(json.dumps(stats), flush=True)

    # --- catalog ---------------------------------------------------------------------------------------------
    def catalog_phase(self):
        cat = self.catalog()
        shards = [dict(s) for s in cat["shards"]]
        oracle, changed = [], 0
        for report in sorted((self.dir / "per-shard").glob("*.json")):
            row = json.loads(report.read_bytes())
            out = row["output"]
            if not out:
                continue
            si = row["shard_index"]
            assert shards[si]["sha256"] == row["native_sha256"]
            assert recipe.file_info((self.dir / "shards" / out["registry"]).read_bytes()) == (
                out["sha256"], out["crc32"], out["registry_bytes"])
            shards[si].update(sha256=out["sha256"], crc32=out["crc32"], frame_count=out["frame_count"],
                              index_bytes=out["index_bytes"], registry_bytes=out["registry_bytes"],
                              registry=PREFIX + out["registry"])
            oracle += (self.dir / "per-shard" / f"{si:05d}.oracle").read_text(encoding="ascii").splitlines()
            changed += 1
        components = [dict(c) for c in cat["components"]]
        for comp in components:
            part = shards[comp["shard_start"]:comp["shard_start"] + comp["shard_count"]]
            comp["digest"] = registry.catalog_component_digest(cat["scale"],
                                                               [registry.catalog_shard_entry_bytes(s, None) for s in part])
            for key in ("frame_count", "index_bytes", "registry_bytes"):
                comp[key] = sum(int(s[key]) for s in part)
        result = registry.write_registry_catalog_index(self.dir / "CreatureSprites-XN.catalog", cat["scale"],
                                                       cat["animations"], components, shards, cat["directory"],
                                                       [c["digest"] for c in components], {})
        registry.read_sealed_catalog_index(self.dir / "CreatureSprites-XN.catalog", result["sha256"])
        (self.dir / "probe-oracle.txt").write_text("\n".join(oracle) + "\n", encoding="ascii")
        summary = dict(parent_catalog_sha256=CATALOG_SHA, catalog_sha256=result["sha256"], rebuilt_shards=changed,
                       oracle_rows=len(oracle))
        (self.dir / "catalog.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=1))

    def status(self):
        print((self.dir / "plan-summary.json").read_text(encoding="utf-8"))
        if (self.dir / "pair-cache.sqlite").exists():
            print("résultats", self.cache_db().execute("SELECT count(DISTINCT key) FROM results").fetchone()[0])


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("phase", choices=("plan", "pairs", "sheets", "catalog", "status"))
    cli.add_argument("--run", default=str(RUN_DEFAULT))
    cli.add_argument("--animations", nargs="+")
    cli.add_argument("--limit", type=int)
    run = Run(cli.parse_args())
    import faulthandler  # a stalled phase leaves its stacks in RUN/stacks.log every 10 minutes
    _stacks = (run.dir / "stacks.log").open("a", encoding="utf-8")
    faulthandler.dump_traceback_later(600, repeat=True, file=_stacks)
    getattr(run, "catalog_phase" if run.args.phase == "catalog" else run.args.phase)()
