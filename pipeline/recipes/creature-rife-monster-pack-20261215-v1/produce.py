"""RIFE 30 fps production for the non-Character creature sprites (recipe G, global pair cache).

Recipe G (creature_interp_30fps.py, validated in game on MGO1/MGLC 2026-12-14) with one change, as in the
Character pack: the RIFE canvas belongs to the pair (square, union of both frames + 48 px, multiple of 64,
min 128, 320 -> 384) instead of to the animation. A pair result then depends only on
  style = (BAM palette, profile identity, fraction flag)  +  HD frame key left  +  HD frame key right
and is computed once for every resref, cycle and animation that carries it.

Scope (default): owners 2, 3 and 7..15 of the Steam dev catalog. Excluded: owners 4/5 (spatial pieces, assemble
first), owner 6 (Character-type NPCs, producer not decided), Solar/Deva 0x7F3B/0x7F3C, shards that already carry
30 fps tables, shards also routed by an excluded animation, resources without BAM palette. Cycles pointing past the
frame table stay native.

Phases (project root; Python 3.11 + PyTorch CUDA + TensorRT):
  $env:PYTHONPATH=".work/rife-trt-20261214-deps;pipeline/scripts;sprite/.work/q3m-runtime-tools-20261003-v1"
  py -3.11 -B pipeline/recipes/creature-rife-monster-pack-20261215-v1/produce.py plan
  ... produce.py pairs [--limit N]        compute missing pairs (resumable, committed per shard)
  ... produce.py sheets                   one V10 sheet per planned shard + oracle
  ... produce.py catalog                  sealed catalog = parent with the rebuilt shards
  ... produce.py status
Options: --run DIR (default .work/creature-rife-monster-pack-20261215-v1), --catalog FILE, --shards DIR,
         --animations 0x.. (explicit selection; owners 4/5 and reserved IDs still refused).
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import hashlib
import json
import pickle
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "pipeline/scripts")]

import creature_interp_30fps as recipe  # noqa: E402
import palette_compact_registry as compact  # noqa: E402
import palette_partner_registry as leaves  # noqa: E402
import run_creature_sprite_x2 as registry  # noqa: E402
from workspace_paths import get_path  # noqa: E402

RUN_DEFAULT = ROOT / ".work/creature-rife-monster-pack-20261215-v1"
CATALOG_SHA = "7A981B137E1E72A9AFF068FBCE7DC12CA24A7B5081F13BEF7808DDA4A48A668F"
MODEL = Path("G:/FrameShiftModels/rife/rife_v426_x2.onnx")
ENGINES = RUN_DEFAULT / "engines"  # shared by every run; built on first use of a canvas size
SCOPE_OWNERS = {2, 3, *range(7, 16)}
REFUSED_OWNERS = {4: "monster_quadrant: assemble pieces first", 5: "multi_new: assemble pieces first",
                  1: "Character: character-rife-pack", 6: "Character-type NPC: producer not decided"}
RESERVED = {"0x7F3B": "Solar", "0x7F3C": "Deva"}
NONE, MARKER = recipe.NONE, recipe.MARKER
BINDINGS = ("img0", "img1", "middle")


def bounds(g):
    return (-2 * g[2], -2 * g[3], 2 * (g[0] - g[2]), 2 * (g[1] - g[3]))


def pair_size(a, b):
    l, t, r, d = bounds(a)
    ll, tt, rr, dd = bounds(b)
    w = max(128, ((max(r, rr) - min(l, ll) + 48 + 63) // 64) * 64)
    h = max(128, ((max(d, dd) - min(t, tt) + 48 + 63) // 64) * 64)
    size = max(w, h)
    return 384 if size == 320 else size


def pair_anchor(a, b, size):
    l, t, r, d = bounds(a)
    ll, tt, rr, dd = bounds(b)
    x0, y0, x1, y1 = min(l, ll), min(t, tt), max(r, rr), max(d, dd)
    return ((size - (x1 - x0)) // 2 - x0) // 2 * 2, ((size - (y1 - y0)) // 2 - y0) // 2 * 2


def frame_key(f):
    return hashlib.sha256(np.asarray(f["geometry"][:4], np.int32).tobytes() + f["I"].tobytes() +
                          f["F"].tobytes()).digest()[:16]


_SDF = None


def sdf_reference():
    """Frozen SDF recipe of the V9 sheets (bounded smoothed signed distance, pad 6)."""
    global _SDF
    if _SDF is None:
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "sdf_trial", ROOT / "docs/measurements/q3m-ankheg-sdf-offline-x2-20261004-v1/sdf_trial.py")
        _SDF = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_SDF)
    return _SDF


def sdf_planes(indices, field):
    from sprite_sdf_registry import planes
    return planes(indices, field)


def read_shard(path, expected):
    raw = Path(path).read_bytes()
    if recipe.file_info(raw) != expected:
        raise ValueError(f"shard differs from catalog: {Path(path).name}")
    v7 = compact.expand(raw) if raw.startswith(compact.MAGIC) else raw
    with tempfile.TemporaryDirectory() as tmp:
        leaf = Path(tmp) / "leaf.registry"
        leaf.write_bytes(v7)
        info = leaves.inspect(leaf, include_frames=True)
    if info["resource_count"] != 1:
        raise ValueError(f"multi-resource shard: {Path(path).name}")
    res = info["resources"][0]
    res["leaf_version"] = info["version"]  # 7, or 9 with SDF/material planes (Doom Guard equipment layers)
    res["frames"] = [dict(f, guide=f["I"].copy(), dep=np.frombuffer(bytes(f["dep"]), np.uint8).copy())
                     for f in res["frames"]]
    res["cycles"] = [list(map(int, c)) for c in res["cycles"]]
    return res


def plan_shard(task):
    """Worker: recipe G pairs of one shard."""
    path, expected, loop_owner, holds_on = task
    try:
        res = read_shard(path, expected)
    except ValueError as exc:
        return dict(error=str(exc))
    cycles, frames = res["cycles"], res["frames"]
    if cycles and len(cycles[-1]) == 3 and cycles[-1][:2] == [NONE, MARKER]:
        return dict(ref=res["resref"], already=True)
    ref = res["resref"]
    loop = loop_owner and ref[4:6] in recipe.ICEWIND_LOOPING
    geo = [tuple(int(x) for x in f["geometry"][:4]) for f in frames]
    keys = [frame_key(f) for f in frames]
    pairs, skipped, holds = {}, collections.Counter(), []
    for c, cy in enumerate(cycles):
        if len(cy) < 2 and not (loop and cy):
            continue
        if any(i >= len(frames) for i in cy):
            skipped["cycle_references_missing_frame"] += 1
            continue
        g = [geo[i] for i in cy]
        if any(x[0] == 0 or x[1] == 0 for x in g) or all(x[0] * x[1] <= 4 for x in g):
            skipped["empty_or_placeholder_cycle"] += 1
            continue
        following = cy[1:] + cy[:1] if loop else cy[1:]
        for s, (i, j) in enumerate(zip(cy, following)):
            if keys[i] == keys[j]:
                skipped["identical_frames"] += 1
                continue
            p = pairs.setdefault((keys[i], keys[j]), [i, j, pair_size(geo[i], geo[j]), []])
            p[3].append((c, s))
        if holds_on:
            # Hold of exactly two slots F,F then G: slots s and s+1 share one native step (half speed).
            n = len(cy)
            for s in range(n - 1):
                f = keys[cy[s]]
                if keys[cy[s + 1]] != f or s + 1 >= len(following) or keys[following[s + 1]] == f:
                    continue
                before = cy[s - 1] if s else (cy[-1] if loop else None)
                if before is not None and keys[before] == f:
                    continue
                i, j = cy[s + 1], following[s + 1]
                holds.append((c, s, keys[i], keys[j], i, j, pair_size(geo[i], geo[j])))
    profile = res["profile"]
    fraction = any(f["F"].any() for f in frames)
    return dict(ref=ref, already=False, source_sha256=res["source_sha256"], kind=int(profile.kind),
                profile_identity=profile.identity, fraction=fraction, frames=len(frames), cycles=len(cycles),
                loop=bool(loop), skipped=dict(skipped),
                pairs=[(l, r, *v) for (l, r), v in pairs.items()], holds=holds)


class Run:
    def __init__(self, args):
        self.dir = Path(args.run)
        self.dir.mkdir(parents=True, exist_ok=True)
        game = Path(get_path("bg2ee_game_root", required=True))
        self.catalog_path = Path(args.catalog) if args.catalog else game / "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
        self.shards_dir = Path(args.shards) if args.shards else game / "iee-assets/creature-sprites"
        self.args = args

    def plan_db(self, write=False):
        path = self.dir / "plan.sqlite"
        if write:
            return sqlite3.connect(path)
        return sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)

    def cache_db(self):
        db = sqlite3.connect(Path(self.args.cache) if self.args.cache else self.dir / "pair-cache.sqlite")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("CREATE TABLE IF NOT EXISTS results(key BLOB PRIMARY KEY, frame BLOB, origin TEXT NOT NULL) "
                   "WITHOUT ROWID")
        return db

    # --- plan ------------------------------------------------------------------------------------------------
    def plan(self):
        t0 = time.perf_counter()
        raw = self.catalog_path.read_bytes()
        cat_sha = hashlib.sha256(raw).hexdigest().upper()
        if not self.args.catalog and cat_sha != CATALOG_SHA:
            raise SystemExit(f"catalog {cat_sha[:16]} is not the inventoried {CATALOG_SHA[:16]}")
        cat = registry.read_sealed_catalog_index(self.catalog_path, cat_sha)
        owners = {a["animation_id"]: a["owner"] for a in cat["animations"]}
        if self.args.animations:
            chosen = {"0x%04X" % int(a, 16) for a in self.args.animations}
            for a in chosen:
                if a not in owners or owners[a] in (1, 4, 5) or (a in RESERVED and not self.args.include_reserved):
                    raise SystemExit(f"{a}: refused ({REFUSED_OWNERS.get(owners.get(a), RESERVED.get(a, 'absent'))})")
        else:
            chosen = {a for a, o in owners.items() if o in SCOPE_OWNERS and a not in RESERVED}
        routes = collections.defaultdict(set)
        for r in cat["directory"]:
            routes[r["shard_index"]].add(r["animation_id"])
        excluded = collections.Counter()
        tasks = {}
        for si, anims in routes.items():
            if not anims & chosen:
                continue
            if anims - chosen:
                excluded["shard_shared_with_excluded_animation"] += 1
                continue
            s = cat["shards"][si]
            loop_owner = any(owners[a] == recipe.ICEWIND_OWNER for a in anims)
            tasks[si] = (str(self.shards_dir / Path(s["registry"]).name),
                         (s["sha256"], s["crc32"], s["registry_bytes"]), loop_owner, bool(self.args.holds))
        palettes = recipe.Palettes()
        path = self.dir / "plan.sqlite"
        path.unlink(missing_ok=True)
        db = self.plan_db(write=True)
        db.executescript("""
        CREATE TABLE meta(key TEXT PRIMARY KEY, value TEXT);
        CREATE TABLE shards(shard_index INTEGER PRIMARY KEY, resref TEXT, animations TEXT, status TEXT,
          style BLOB, frames INTEGER, unique_pairs INTEGER, skipped TEXT);
        CREATE TABLE pairs(key BLOB PRIMARY KEY, size INTEGER, rep_shard INTEGER, rep_left INTEGER,
          rep_right INTEGER, shard_count INTEGER, slot_count INTEGER) WITHOUT ROWID;
        CREATE TABLE slots(shard_index INTEGER, cycle INTEGER, slot INTEGER, key BLOB);
        CREATE TABLE holds(shard_index INTEGER, cycle INTEGER, slot INTEGER, key BLOB);
        """)
        pairs = {}
        stats = collections.Counter(excluded)
        with concurrent.futures.ProcessPoolExecutor(max_workers=16) as pool:
            futs = {pool.submit(plan_shard, t): si for si, t in tasks.items()}
            for n, fut in enumerate(concurrent.futures.as_completed(futs), 1):
                si, row = futs[fut], fut.result()
                anims = ",".join(sorted(routes[si]))
                if "error" in row:
                    stats["unreadable_shard"] += 1
                    db.execute("INSERT INTO shards VALUES(?,?,?,?,?,?,?,?)",
                               (si, None, anims, "unreadable: " + row["error"], None, 0, 0, None))
                    continue
                if row["already"]:
                    stats["already_interpolated"] += 1
                    db.execute("INSERT INTO shards VALUES(?,?,?,?,?,?,?,?)",
                               (si, row["ref"], anims, "already", None, 0, 0, None))
                    continue
                try:
                    pal = palettes.get(row["ref"], row["source_sha256"], row["kind"])
                except ValueError as exc:
                    stats["no_palette"] += 1
                    db.execute("INSERT INTO shards VALUES(?,?,?,?,?,?,?,?)",
                               (si, row["ref"], anims, f"no-palette: {exc}", None, row["frames"], 0, None))
                    continue
                style = hashlib.sha256(pal.tobytes() + row["profile_identity"].encode() +
                                       bytes([row["fraction"]])).digest()[:16]
                status = "todo" if row["pairs"] else "nothing"
                stats[status] += 1
                db.execute("INSERT INTO shards VALUES(?,?,?,?,?,?,?,?)",
                           (si, row["ref"], anims, status, style, row["frames"], len(row["pairs"]),
                            json.dumps(row["skipped"])))
                slot_rows = []
                for hl, hr, i, j, size, slots in row["pairs"]:
                    key = style + hl + hr
                    p = pairs.get(key)
                    if p is None:
                        p = pairs[key] = [size, si, i, j, 0, 0]
                    p[4] += 1
                    p[5] += len(slots)
                    slot_rows += [(si, c, s, key) for c, s in slots]
                db.executemany("INSERT INTO slots VALUES(?,?,?,?)", slot_rows)
                for c, s, hl, hr, i, j, size in row["holds"]:
                    key = style + hl + hr
                    db.execute("INSERT INTO holds VALUES(?,?,?,?)", (si, c, s, key))
                    for q in (b"\x01", b"\x03"):  # quarter steps t=0.25 and t=0.75 of the F->G transition
                        p = pairs.setdefault(key + q, [size, si, i, j, 0, 0])
                        p[4] += 1
                        p[5] += 1
                    stats["holds"] += 1
                if n % 1000 == 0:
                    print(f"plan {n}/{len(futs)} · {time.perf_counter() - t0:.0f} s", flush=True)
        db.executemany("INSERT INTO pairs VALUES(?,?,?,?,?,?,?)", [(k, *v) for k, v in pairs.items()])
        db.execute("CREATE INDEX slots_shard ON slots(shard_index)")
        sizes = collections.Counter(v[0] for v in pairs.values())
        summary = dict(catalog=str(self.catalog_path), catalog_sha256=cat_sha, animations=sorted(chosen),
                       holds=bool(self.args.holds),
                       shards=dict(stats), unique_pairs=len(pairs), slots=sum(v[5] for v in pairs.values()),
                       canvases={str(k): v for k, v in sorted(sizes.items())},
                       canvas_pixels=sum(v[0] ** 2 for v in pairs.values()),
                       seconds=round(time.perf_counter() - t0, 1))
        db.executemany("INSERT INTO meta VALUES(?,?)", [(k, json.dumps(v)) for k, v in summary.items()])
        db.commit()
        (self.dir / "plan-summary.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({k: v for k, v in summary.items() if k != "animations"}, indent=1))

    def meta(self, plan, key):
        return json.loads(plan.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()[0])

    # --- pairs -----------------------------------------------------------------------------------------------
    def pairs(self):
        import torch
        plan, cache = self.plan_db(), self.cache_db()
        cat = registry.read_sealed_catalog_index(self.catalog_path, self.meta(plan, "catalog_sha256"))
        done = {k for (k,) in cache.execute("SELECT key FROM results")}
        todo = collections.defaultdict(list)
        for key, size, si, i, j in plan.execute("SELECT key,size,rep_shard,rep_left,rep_right FROM pairs "
                                                "ORDER BY rep_shard"):
            if key not in done:
                todo[si].append((key, size, i, j))
        order = sorted(todo)[:self.args.limit]
        print(f"{sum(len(todo[s]) for s in order)} paires à calculer sur {len(order)} shards", flush=True)
        palettes = recipe.Palettes()
        engines, cand_cache = {}, {}
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=12)
        stats = collections.Counter()
        start = time.perf_counter()
        try:
            for n, si in enumerate(order, 1):
                s = cat["shards"][si]
                res = read_shard(self.shards_dir / Path(s["registry"]).name,
                                 (s["sha256"], s["crc32"], s["registry_bytes"]))
                profile, frames = res["profile"], res["frames"]
                pal = palettes.get(res["resref"], res["source_sha256"], profile.kind)
                fraction = any(f["F"].any() for f in frames)
                ck = (pal.tobytes(), profile.identity, fraction)
                if ck not in cand_cache:
                    cand_cache[ck] = recipe.candidates(profile, pal, fraction)
                cands = cand_cache[ck]
                decoded = {}

                def canvas(i, d, ox, oy):
                    if (i, d, ox, oy) not in decoded:
                        f = frames[i]
                        w, h, cx, cy, _ = f["geometry"]
                        can = np.zeros((d, d, 4), np.uint8)
                        px, py = ox - 2 * cx, oy - 2 * cy
                        assert px >= 0 and py >= 0 and px + 2 * w <= d and py + 2 * h <= d, (res["resref"], i)
                        can[py:py + 2 * h, px:px + 2 * w] = profile.decode(f["I"], f["F"], pal)
                        op = can[..., 3] > 0
                        rgb = can[..., :3]
                        if op.any():
                            idx = recipe.ndimage.distance_transform_edt(~op, return_distances=False,
                                                                        return_indices=True)
                            rgb = rgb[idx[0], idx[1]]
                        decoded[(i, d, ox, oy)] = (can, np.ascontiguousarray(rgb))
                    return decoded[(i, d, ox, oy)]
                tasks = []
                for key, size, i, j in todo[si]:
                    a, b = frames[i]["geometry"], frames[j]["geometry"]
                    assert frame_key(frames[i]) == key[16:32] and frame_key(frames[j]) == key[32:48], (si, i, j)
                    ox, oy = pair_anchor(a, b, size)
                    L, Lrgb = canvas(i, size, ox, oy)
                    R, Rrgb = canvas(j, size, ox, oy)
                    if size not in engines:
                        engines[size] = Midpoint(self.engine(size))
                    mid = engines[size](Lrgb, Rrgb)
                    if len(key) == 48:
                        tasks.append((key, pool.submit(finish, L, R, mid, cands, frames[i], ox, oy, profile)))
                    else:  # quarter step: midpoint of (F, mid) or (mid, G), body SDF at t
                        quarter = key[48]
                        mq = (engines[size](Lrgb, mid) if quarter == 1 else engines[size](mid, Rrgb))
                        tasks.append((key, pool.submit(finish, L, R, mq, cands, frames[i], ox, oy, profile,
                                                       quarter / 4)))
                    stats["canvas_pixels"] += size * size
                rows = []
                for key, task in tasks:
                    frame = task.result()
                    stats["computed" if frame is not None else "empty"] += 1
                    rows.append((key, None if frame is None else pickle.dumps(frame, protocol=5), "monster-pack-rife"))
                cache.executemany("INSERT INTO results VALUES(?,?,?)", rows)
                cache.commit()
                if n % 50 == 0 or n == len(order):
                    print(f"{n}/{len(order)} · {res['resref']} · {stats['computed'] + stats['empty']} paires · "
                          f"{time.perf_counter() - start:.1f} s", flush=True)
        finally:
            pool.shutdown()
            with (self.dir / "timing.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps(dict(phase="pairs", shards=len(order), **stats, gpu=torch.cuda.get_device_name(),
                                        seconds=round(time.perf_counter() - start, 3))) + "\n")

    def engine(self, size):
        path = ENGINES / f"rife-v426-{size}x{size}-fp16.engine"
        if not path.exists():
            build_engine(path, size)
        return path

    # --- sheets ----------------------------------------------------------------------------------------------
    def sheets(self):
        plan, cache = self.plan_db(), self.cache_db()
        cat = registry.read_sealed_catalog_index(self.catalog_path, self.meta(plan, "catalog_sha256"))
        (self.dir / "shards").mkdir(exist_ok=True)
        (self.dir / "per-shard").mkdir(exist_ok=True)
        stats = collections.Counter()
        start = time.perf_counter()
        for si, ref, anims in plan.execute("SELECT shard_index,resref,animations FROM shards WHERE status='todo' "
                                           "ORDER BY shard_index").fetchall():
            report = self.dir / "per-shard" / f"{si:05d}.json"
            if report.exists():
                stats["already_written"] += 1
                continue
            s = cat["shards"][si]
            res = read_shard(self.shards_dir / Path(s["registry"]).name,
                             (s["sha256"], s["crc32"], s["registry_bytes"]))
            assert res["resref"] == ref
            frames, cycles = list(res["frames"]), res["cycles"]
            nc, nf = len(cycles), len(frames)
            slots = plan.execute("SELECT cycle,slot,key FROM slots WHERE shard_index=? ORDER BY cycle,slot",
                                 (si,)).fetchall()
            index_of, missing, empty = {}, 0, 0
            cycles = [list(cy) for cy in cycles]
            hold_rows = (plan.execute("SELECT cycle,slot,key FROM holds WHERE shard_index=? ORDER BY cycle,slot",
                                      (si,)).fetchall()
                         if plan.execute("SELECT 1 FROM sqlite_master WHERE name='holds'").fetchone() else [])
            hold_table = {}
            if hold_rows:  # keep the sheet under the x2 decoded index limit (DLL and writer): drop excess holds
                area = {frame_key(f): 4 * int(f["geometry"][0]) * int(f["geometry"][1]) for f in frames}
                budget = int(registry.maximum_registry_bytes(2) * 0.98)
                budget -= sum(area[frame_key(f)] for f in frames)
                budget -= sum(area[k[16:32]] for k in {k for _, _, k in slots})
                kept_rows = []
                for row_ in hold_rows:
                    cost = 3 * area[row_[2][16:32]]
                    if cost <= budget:
                        budget -= cost
                        kept_rows.append(row_)
                    else:
                        stats["holds_dropped_index_limit"] += 1
                hold_rows = kept_rows
            # Native copies of the midpoint first: frames below the first table frame are not "intermediate"
            # for the runtime (no half-step walk offset, shown in the native phase).
            for c, s_, key in hold_rows:
                rows = [cache.execute("SELECT frame FROM results WHERE key=?", (k,)).fetchone()
                        for k in (key, key + b"\x01", key + b"\x03")]
                if any(r is None for r in rows):
                    missing += 1
                    continue
                if rows[0][0] is None:
                    stats["hold_without_midpoint"] += 1
                    continue
                cycles[c][s_ + 1] = len(frames)
                frames.append(pickle.loads(rows[0][0]))
                hold_table[(c, s_)] = rows[1][0]
                hold_table[(c, s_ + 1)] = rows[2][0]
                stats["holds_applied"] += 1
            for c_, s2, key in slots:
                if (c_, s2) in hold_table or key in index_of:
                    continue
                row = cache.execute("SELECT frame FROM results WHERE key=?", (key,)).fetchone()
                if row is None:
                    missing += 1
                    index_of[key] = None
                elif row[0] is None:
                    empty += 1
                    index_of[key] = NONE
                else:
                    index_of[key] = len(frames)
                    frames.append(pickle.loads(row[0]))
            if missing:
                stats["missing_pairs"] += 1
                continue
            table = [[NONE] * len(cy) for cy in cycles]
            for c, s_, key in slots:
                if (c, s_) not in hold_table:
                    table[c][s_] = index_of[key]
            for (c, s_), blob in hold_table.items():
                if blob is None:
                    table[c][s_] = NONE
                else:
                    table[c][s_] = len(frames)
                    frames.append(pickle.loads(blob))
            added = len(frames) - nf
            output = None
            if added and res["leaf_version"] == 9:
                for f in frames[nf:]:  # same SDF recipe as the installed V9 sheets (Ankheg/Doom Guard, 2026-10-04)
                    i = f["I"]
                    field = sdf_reference().reconstruct(i)[0] if np.any(i >= 2) else \
                        np.full((i.shape[0] + 12, i.shape[1] + 12), -4, np.float32)
                    f["S"], f["M"] = sdf_planes(i, field)
            if added:
                with tempfile.TemporaryDirectory() as tmp:
                    leaf = Path(tmp) / "leaf.registry"
                    info = leaves.write(leaf, [dict(resref=ref, source_sha256=res["source_sha256"], frames=frames,
                                                    cycles=cycles + table + [[NONE, MARKER, nc]])], res["profile"],
                                       version=res["leaf_version"])
                    blob = compact.compact(leaf.read_bytes())
                sha, crc, size = recipe.file_info(blob)
                path = self.dir / "shards" / registry.catalog_shard_filename(sha)
                if not path.exists():
                    path.with_suffix(".tmp").write_bytes(blob)
                    path.with_suffix(".tmp").replace(path)
                output = dict(sha256=sha, crc32=crc, registry_bytes=size, frame_count=info["frame_count"],
                              index_bytes=info["index_bytes"], registry=path.name,
                              size_warnings=registry.sheet_size_warnings(info["frame_count"], info["index_bytes"]))
                if output["size_warnings"]:
                    print(f"ALERTE taille {ref}: {'; '.join(output['size_warnings'])}", flush=True)
                    stats["size_warnings"] += 1
                model = anims.split(",")[0].removeprefix("0x")
                with (self.dir / "per-shard" / f"{si:05d}.oracle").open("w", encoding="ascii", newline="\n") as f:
                    for c, cy in enumerate(cycles):
                        for k, native in enumerate(cy):
                            if native == NONE:  # BAM "no frame" slot: nothing for the probe to resolve
                                continue
                            m = table[c][k]
                            f.write(f"{model} {ref} {c} {k} {native} {m if m != NONE else -1}\n")
            stats["written" if added else "no_frame_added"] += 1
            row = dict(shard_index=si, ref=ref, animations=anims.split(","), native_frames=nf, frames_added=added,
                       interpolated_slots=sum(m != NONE for t in table for m in t), empty_pairs=empty,
                       native_sha256=s["sha256"], output=output)
            report.write_text(json.dumps(row, indent=1) + "\n", encoding="utf-8")
            if (stats["written"] + stats["no_frame_added"]) % 500 == 0:
                print(f"sheets {dict(stats)} · {time.perf_counter() - start:.0f} s", flush=True)
        with (self.dir / "timing.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(dict(phase="sheets", **stats, seconds=round(time.perf_counter() - start, 3))) + "\n")
        print(json.dumps(stats), flush=True)

    # --- catalog ---------------------------------------------------------------------------------------------
    def catalog(self):
        plan = self.plan_db()
        cat_sha = self.meta(plan, "catalog_sha256")
        cat = registry.read_sealed_catalog_index(self.catalog_path, cat_sha)
        source_routes = {r["shard_index"]: r["resref"] for r in cat["directory"]}
        parent_path = self.catalog_path
        if self.args.base_catalog:  # apply the rebuilt shards onto another catalog with the same shard layout
            parent_path = Path(self.args.base_catalog)
            cat_sha = hashlib.sha256(parent_path.read_bytes()).hexdigest().upper()
            cat = registry.read_sealed_catalog_index(parent_path, cat_sha)
            base_routes = {r["shard_index"]: r["resref"] for r in cat["directory"]}
            assert base_routes == source_routes, "base catalog has another shard layout"
        shards = [dict(s) for s in cat["shards"]]
        todo = [si for (si,) in plan.execute("SELECT shard_index FROM shards WHERE status='todo'")]
        oracle, changed = [], 0
        for si in todo:
            report = self.dir / "per-shard" / f"{si:05d}.json"
            if not report.exists():
                raise SystemExit(f"shard {si} has no sheet report: run sheets first")
            out = json.loads(report.read_bytes())["output"]
            if not out:
                continue
            assert recipe.file_info((self.dir / "shards" / out["registry"]).read_bytes()) == (
                out["sha256"], out["crc32"], out["registry_bytes"])
            shards[si].update(sha256=out["sha256"], crc32=out["crc32"], frame_count=out["frame_count"],
                              index_bytes=out["index_bytes"], registry_bytes=out["registry_bytes"],
                              registry="iee-assets/creature-sprites/" + out["registry"])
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
        (self.dir / "probe-oracle.txt").write_text("\n".join(oracle) + "\n", encoding="ascii")
        summary = dict(parent_catalog=str(parent_path), parent_catalog_sha256=cat_sha,
                       catalog_sha256=result["sha256"], rebuilt_shards=changed, oracle_rows=len(oracle))
        (self.dir / "catalog.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
        print(json.dumps(summary, indent=1))

    def status(self):
        plan, cache = self.plan_db(), self.cache_db()
        cache.execute(f"ATTACH DATABASE '{(self.dir / 'plan.sqlite').resolve().as_posix()}' AS plan")
        total, cached, empty = cache.execute(
            "SELECT count(*), sum(r.key IS NOT NULL), sum(r.key IS NOT NULL AND r.frame IS NULL) "
            "FROM plan.pairs p LEFT JOIN results r ON r.key=p.key").fetchone()
        shards = dict(plan.execute("SELECT substr(status,1,12),count(*) FROM shards GROUP BY 1"))
        written = len(list((self.dir / "per-shard").glob("*.json"))) if (self.dir / "per-shard").exists() else 0
        print(json.dumps(dict(pairs=total, cached=cached, cached_empty=empty, shards=shards,
                              sheet_reports=written), indent=1))


def finish(L, R, rgb, cands, left, ox, oy, profile, t=0.5):
    """Recipe G finish for one pair (creature_interp_30fps.interpolate_animation, per pair)."""
    Icand, Ccand, tree = cands
    m = (L[..., 3] > 0) | (R[..., 3] > 0)
    if m.any():
        lab = recipe.to_oklab(rgb[m])
        eL = np.sqrt(((lab - recipe.to_oklab(L[..., :3][m])) ** 2).sum(-1)).mean()
        eR = np.sqrt(((lab - recipe.to_oklab(R[..., :3][m])) ** 2).sum(-1)).mean()
    else:
        eL = eR = 0.0
    side = R if eR < eL else L
    bL, bR = L[..., 3] == 255, R[..., 3] == 255
    body = (((1 - t) * recipe.sdf(bL) + t * recipe.sdf(bR)) < 0) if (bL.any() or bR.any()) else bL
    Ip = np.zeros(L.shape[:2], np.uint8)
    Cp = np.zeros_like(Ip)
    Ip[(side[..., 3] == 127) & ~body] = 1
    if body.any():
        _, nn = tree.query(recipe.to_oklab(rgb[body]))
        Ip[body] = Icand[nn]
        Cp[body] = Ccand[nn]
    new, _, _ = recipe.frame_from_canvas(Ip, Cp, left, ox, oy, profile)
    return new


def build_engine(path, size):
    import tensorrt as trt
    logger = trt.Logger(trt.Logger.WARNING)
    path.parent.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    builder = trt.Builder(logger)
    network = builder.create_network()
    parser = trt.OnnxParser(network, logger)
    if not parser.parse(MODEL.read_bytes()):
        raise RuntimeError("\n".join(str(parser.get_error(i)) for i in range(parser.num_errors)))
    config = builder.create_builder_config()
    config.set_flag(trt.BuilderFlag.FP16)
    config.builder_optimization_level = 2
    config.set_memory_pool_limit(trt.MemoryPoolType.WORKSPACE, 2 * 1024**3)
    profile = builder.create_optimization_profile()
    dims = (1, 3, size, size)
    for name in BINDINGS[:2]:
        profile.set_shape(name, dims, dims, dims)
    assert config.add_optimization_profile(profile) == 0
    serialized = builder.build_serialized_network(network, config)
    if serialized is None:
        raise RuntimeError(f"TensorRT build failed for {size}")
    tmp = path.with_suffix(".tmp")
    tmp.write_bytes(bytes(serialized))
    tmp.replace(path)
    row = dict(size=size, seconds=round(time.perf_counter() - start, 1), bytes=path.stat().st_size,
               model_sha256=hashlib.sha256(MODEL.read_bytes()).hexdigest().upper(), tensorrt=trt.__version__)
    with (path.parent / "build-report.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")
    print(json.dumps(row), flush=True)


class Midpoint:
    """RIFE v4.26 midpoint, fixed square shape, CUDA graph (validated runner, without padding)."""

    def __init__(self, path):
        import tensorrt as trt
        import torch
        self.torch = torch
        runtime = trt.Runtime(trt.Logger(trt.Logger.WARNING))
        self.engine = runtime.deserialize_cuda_engine(path.read_bytes())
        self.context = self.engine.create_execution_context()
        self.stream = torch.cuda.Stream()
        size = int(path.stem.split("-")[2].split("x")[0])
        for name in BINDINGS[:2]:
            assert self.context.set_input_shape(name, (1, 3, size, size))
        assert not self.context.infer_shapes()
        self.images = {}
        self.pinned = [torch.empty((size, size, 3), dtype=torch.uint8, pin_memory=True) for _ in range(2)]
        for name in BINDINGS:
            tensor = torch.zeros(tuple(self.context.get_tensor_shape(name)), device="cuda", dtype=torch.float32)
            self.images[name] = tensor
            assert self.context.set_tensor_address(name, tensor.data_ptr())
        self.stream.wait_stream(torch.cuda.current_stream())
        with torch.cuda.stream(self.stream):
            assert self.context.execute_async_v3(self.stream.cuda_stream)
        self.stream.synchronize()
        self.graph = torch.cuda.CUDAGraph()
        with torch.cuda.graph(self.graph, stream=self.stream):
            assert self.context.execute_async_v3(self.stream.cuda_stream)

    def __call__(self, left, right):
        torch = self.torch
        with torch.cuda.stream(self.stream):
            for name, image, buf in zip(BINDINGS[:2], (left, right), self.pinned, strict=True):
                buf.numpy()[:] = image
                self.images[name][0].copy_(buf.to("cuda", non_blocking=True).permute(2, 0, 1))
                self.images[name].div_(255)
            self.graph.replay()
            y = self.images["middle"][0].permute(1, 2, 0)
            return y.mul(255).round_().clamp_(0, 255).to(torch.uint8).cpu().numpy()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("phase", choices=("plan", "pairs", "sheets", "catalog", "status"))
    cli.add_argument("--run", default=str(RUN_DEFAULT))
    cli.add_argument("--catalog")
    cli.add_argument("--shards", help="native shard folder (default: installed creature-sprites)")
    cli.add_argument("--animations", nargs="+")
    cli.add_argument("--limit", type=int)
    cli.add_argument("--holds", action="store_true", help="plan: 2-slot holds get t=0.25/0.5/0.75 (v2)")
    cli.add_argument("--cache", help="pair cache to share (default RUN/pair-cache.sqlite)")
    cli.add_argument("--include-reserved", action="store_true",
                     help="plan: accept Solar/Deva in --animations (Q3m accepted 2026-10-07; asked 2026-12-16)")
    cli.add_argument("--base-catalog", help="catalog: parent to patch (same shard layout as --catalog)")
    run = Run(cli.parse_args())
    getattr(run, run.args.phase)()
