"""RIFE 30 FPS production for the 78 playable Character models from plan.sqlite (plan.py).

Each unique HD pair is computed once and stored, already encoded, in a persistent cache:
  pair-cache.sqlite  results(left, right, desc, payload, origin)  desc NULL = native kept (unsafe silhouette)
Then one V7 sheet per resref is written from the cache, shared by every model routing that resref.

Phases (run from the project root, Python 3.11 + PyTorch CUDA + TensorRT, PYTHONPATH as the 6110 recipe):
  produce.py harvest            import the 0x6110 results from its sheets and oracles (no GPU)
  produce.py pairs [--refs ..]  compute the missing in-scope pairs, grouped by representative resref
  produce.py sheets [--refs ..] write the sheets, oracles and per-resref reports
  produce.py status             cache and sheet coverage
"""
from __future__ import annotations

import argparse
import collections
import functools
import json
import sqlite3
import struct
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RECIPE_6110 = ROOT / "pipeline/recipes/character-rife-6110-20261214-v1"
sys.path[:0] = [str(ROOT / "pipeline/scripts"), str(RECIPE_6110)]

import numpy as np  # noqa: E402

import creature_interp_30fps as recipe  # noqa: E402
import palette_compact_registry as compact  # noqa: E402
import palette_registry as v6  # noqa: E402
from palette_q3m_partners import PROFILE_BYTES  # noqa: E402
from workspace_paths import get_path  # noqa: E402

RUN = ROOT / ".work/character-rife-pack-20261215-v1"
PLAN = RUN / "plan.sqlite"
CACHE = RUN / "pair-cache.sqlite"
RUN_6110 = ROOT / ".work/character-rife-6110-complet-20261214-v1"
WALK_6110 = ROOT / ".work/chfb1g11-rife-6110-20261214-v1/candidate-rife"
AUTHORITY = ROOT / "output/characters-xbr-gpu-q3m-cpu-20261207-v1/candidat.json"
NONE = recipe.NONE
FRAME = struct.Struct("<HHhhB")


@functools.cache
def producer_6110():
    """The 6110 producer (engines, canvases, RIFE, fit, finish), loaded by path: same module name as this file."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("produce_6110", RECIPE_6110 / "produce.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def plan_db():
    return sqlite3.connect(PLAN.resolve().as_uri() + "?mode=ro", uri=True)


def cache_db():
    db = sqlite3.connect(CACHE)
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS results(left BLOB NOT NULL, right BLOB NOT NULL, desc BLOB, "
               "payload BLOB, origin TEXT NOT NULL, PRIMARY KEY(left,right)) WITHOUT ROWID")
    return db


def catalog_path():
    return Path(get_path("bg2ee_game_root", required=True)) / "iee-assets/creature-sprites/CreatureSprites-XN.catalog"


def native_frame_keys(meta, planes):
    """HD frame keys of a native V6 sheet (plan.py / produce.py identity, 16 bytes)."""
    import hashlib
    nf, = struct.unpack_from("<I", meta, 72)
    desc = list(v6.FRAME.iter_unpack(meta[80:80 + nf * v6.FRAME_BYTES]))
    keys, pos = [], 0
    for row in desc:
        stored = []
        for size_at, codec_at in ((8, 5), (266, 267)):
            part = planes[pos:pos + row[size_at]]
            pos += row[size_at]
            stored.append(zlib.decompress(part) if row[codec_at] == 2 else part)
        i = np.frombuffer(stored[0], np.uint8)
        f = np.frombuffer(stored[1], np.uint8) if stored[1] else np.zeros_like(i)
        keys.append(hashlib.sha256(FRAME.pack(*row[:5]) + i.tobytes() + f.tobytes()).digest()[:16])
    return desc, keys, pos


def encode(geometry, encoded):
    """Exactly the V7 frame encoding of the 6110 write_shard, kept as bytes."""
    w, h, x, y, tr = geometry
    i, f, dep, reps = encoded
    flags = int(bool(f.any()))
    parts, codes = [], []
    for plain in (i.tobytes(), f.tobytes() if flags else b""):
        packed = zlib.compress(plain, 6) if plain else plain
        use = len(packed) < len(plain)
        parts.append(packed if use else plain)
        codes.append(2 if use else 0)
    desc = v6.FRAME.pack(w, h, x, y, tr, codes[0], flags, 0, len(parts[0]), *reps, dep.tobytes(),
                         len(parts[1]), codes[1])
    return desc, parts[0] + parts[1]


def slot_pairs(plan, ref):
    """(cycle, slot) -> pair_id, and pair order of first occurrence (6110 sheet order)."""
    rows = plan.execute("SELECT cycle,slot,pair_id FROM slots WHERE resref=? ORDER BY cycle,slot", (ref,)).fetchall()
    order = list(dict.fromkeys(p for _, _, p in rows))
    return {(c, s): p for c, s, p in rows}, order


# --- harvest -------------------------------------------------------------------------------------------------

def harvest_sheet(plan, cache, ref, sheet, oracle_lines, origin, counters):
    meta, planes = compact.expand_metadata(sheet.read_bytes())
    assert struct.unpack_from("<8s6I", meta)[1] == 7, sheet
    nf, = struct.unpack_from("<I", meta, 72)
    off = 80 + PROFILE_BYTES
    desc_raw = [meta[off + k * v6.FRAME_BYTES: off + (k + 1) * v6.FRAME_BYTES] for k in range(nf)]
    desc = [v6.FRAME.unpack(d) for d in desc_raw]
    starts, pos = [], 0
    for row in desc:
        starts.append(pos)
        pos += row[8] + row[266]
    assert pos == len(planes), sheet
    slots, _ = slot_pairs(plan, ref)
    keys = {p: (l, r) for p, l, r in plan.execute(
        "SELECT pair_id,hd_left,hd_right FROM pairs WHERE pair_id IN (SELECT pair_id FROM slots WHERE resref=?)",
        (ref,))}
    seen = {}
    for line in oracle_lines:
        _, name, c, s, native, mid = line.split()
        assert name == ref
        pid = slots.get((int(c), int(s)))
        mid = int(mid)
        if pid is None:
            assert mid < 0, (ref, line)
            continue
        value = (None, None) if mid < 0 else (desc_raw[mid], planes[starts[mid]:starts[mid] + desc[mid][8] +
                                                                    desc[mid][266]])
        if seen.setdefault(pid, value) != value:
            counters["same_pair_two_results_in_one_sheet"] += 1
    for pid, (d, payload) in seen.items():
        left, right = keys[pid]
        old = cache.execute("SELECT desc,payload FROM results WHERE left=? AND right=?", (left, right)).fetchone()
        if old is None:
            cache.execute("INSERT INTO results VALUES(?,?,?,?,?)", (left, right, d, payload, origin))
            counters["harvested"] += 1
        elif tuple(old) != (d, payload):
            counters["harvest_conflicts_kept_first"] += 1
        else:
            counters["harvest_duplicates_identical"] += 1


def harvest():
    plan, cache = plan_db(), cache_db()
    counters = collections.Counter()
    walk = [line for line in (WALK_6110 / "probe-oracle.txt").read_text().splitlines() if " CHFB1G11 " in line]
    walk_sheet = WALK_6110 / "shards" / json.loads((WALK_6110 / "report.json").read_bytes())["shard"]
    harvest_sheet(plan, cache, "CHFB1G11", walk_sheet, walk,
                  "6110-walk-validated", counters)
    for report in sorted((RUN_6110 / "per-shard").glob("*.json")):
        row = json.loads(report.read_bytes())
        oracle = report.with_suffix(".oracle")
        if not row["output"]:
            continue
        harvest_sheet(plan, cache, row["ref"], RUN_6110 / "shards" / row["output"]["registry"],
                      oracle.read_text().splitlines(), "6110-complet", counters)
    cache.commit()
    print(json.dumps(counters), flush=True)


# --- pairs ---------------------------------------------------------------------------------------------------

def compute_pairs(refs=None, limit=None):
    import concurrent.futures
    import torch
    p6110 = producer_6110()
    plan, cache = plan_db(), cache_db()
    done = set(cache.execute("SELECT left,right FROM results"))
    todo = collections.defaultdict(list)
    for pid, l, r, ref, i, j in plan.execute("SELECT pair_id,hd_left,hd_right,rep_resref,rep_left,rep_right "
                                             "FROM pairs WHERE in_scope=1 ORDER BY rep_resref,pair_id"):
        if (l, r) not in done and (refs is None or ref in refs):
            todo[ref].append((pid, l, r, i, j))
    order = sorted(todo, key=lambda s: (not s.startswith("C"), s))[:limit]
    print(f"{sum(len(todo[r]) for r in order)} paires à calculer sur {len(order)} resrefs", flush=True)
    authority = json.loads(AUTHORITY.read_bytes())["resources"]
    catalog = catalog_path()
    _, _, fitting, colors, _ = p6110.palette_data()
    fit = p6110.Fit(fitting)
    lut = torch.from_numpy(colors).to(device="cuda", dtype=torch.float32).div_(255)
    engines = {}
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=8)
    start = time.perf_counter()
    stats = collections.Counter()
    try:
        for n, ref in enumerate(order, 1):
            name, _, frames, _, _, _ = p6110.source(catalog, authority[ref])
            assert name == ref
            canvas = functools.lru_cache(maxsize=128)(lambda i, d, x, y: p6110.make_canvas(frames[i], d, x, y))
            tasks = []
            for pid, left, right, i, j in todo[ref]:
                l, r = frames[i], frames[j]
                assert (l[3][:16], r[3][:16]) == (left, right), (ref, pid)
                size, ox, oy, box = p6110.pair_geometry(l[0], r[0])
                if size == 320:
                    size, ox, oy = 384, ox + 32, oy + 32
                    box = tuple(slice(s.start + 32, s.stop + 32) for s in box)
                if size not in engines:
                    engines[size] = p6110.Motion(size, lut)
                a, b = canvas(i, size, ox, oy), canvas(j, size, ox, oy)
                sy, sx = box
                mid = engines[size].run(a, b, box)
                w, h, x, y, _ = l[0]
                px, py = ox - 2 * x - sx.start, oy - 2 * y - sy.start
                region = (slice(py, py + 2 * h), slice(px, px + 2 * w))
                tasks.append((left, right, l[0], pool.submit(
                    p6110.finish, fit, colors, l, (a[0][sy, sx], a[1][sy, sx]), (b[0][sy, sx], b[1][sy, sx]),
                    region, mid)))
                stats["canvas_pixels"] += size * size
            rows = []
            for left, right, geometry, task in tasks:
                encoded = task.result()
                d, payload = (None, None) if encoded is None else encode(geometry, encoded)
                stats["unsafe_native" if encoded is None else "computed"] += 1
                rows.append((left, right, d, payload, "pack-rife"))
            cache.executemany("INSERT INTO results VALUES(?,?,?,?,?)", rows)
            cache.commit()
            if n % 20 == 0 or n == len(order):
                print(f"{n}/{len(order)} · {ref} · {stats['computed'] + stats['unsafe_native']} paires · "
                      f"{time.perf_counter() - start:.1f} s", flush=True)
    finally:
        pool.shutdown()
        with (RUN / "timing.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(dict(phase="pairs", refs=len(order), **stats,
                                    seconds=round(time.perf_counter() - start, 3))) + "\n")


# --- sheets --------------------------------------------------------------------------------------------------

def write_sheet(plan, cache, profiles, authority, catalog, ref, models):
    native_blob = (catalog.parent / Path(authority[ref]["registry"]).name).read_bytes()
    assert recipe.file_info(native_blob)[0] == authority[ref]["sha256"], ref
    meta, planes = compact.expand_metadata(native_blob)
    name, source, nf, nc = struct.unpack_from("<8s32sII", meta, 32)
    assert name.rstrip(b"\0").decode() == ref
    desc, keys, used = native_frame_keys(meta, planes)
    assert used == len(planes)
    native_desc = meta[80:80 + nf * v6.FRAME_BYTES]
    cycles, pos = [], 80 + nf * v6.FRAME_BYTES
    for _ in range(nc):
        size, = struct.unpack_from("<I", meta, pos)
        cycles.append(list(struct.unpack_from(f"<{size}I", meta, pos + 4)))
        pos += 4 + 4 * size
    slots, order = slot_pairs(plan, ref)
    pair_keys = {p: l + r for p, l, r in plan.execute("SELECT pair_id,hd_left,hd_right FROM pairs WHERE pair_id IN "
                                                      "(SELECT pair_id FROM slots WHERE resref=?)", (ref,))}
    computed, index_of, missing, unsafe = [], {}, 0, 0
    for pid in order:
        key = pair_keys[pid]
        row = cache.execute("SELECT desc,payload FROM results WHERE left=? AND right=?", (key[:16], key[16:])).fetchone()
        if row is None:
            missing += 1
        elif row[0] is None:
            unsafe += 1
        else:
            index_of[pid] = nf + len(computed)
            computed.append(row)
    if missing:
        return dict(ref=ref, status="missing-pairs", missing_pairs=missing)
    table = [[index_of.get(slots.get((c, s)), NONE) for s in range(len(cy))] for c, cy in enumerate(cycles)]
    # Check slot keys against the native frames: the sheet must carry exactly the plan pairs.
    for (c, s), pid in slots.items():
        cy = cycles[c]
        j = cy[(s + 1) % len(cy)]
        assert pair_keys[pid] == keys[cy[s]] + keys[j], (ref, c, s)
    output = None
    if computed:
        profile = profiles(ref, source.hex())
        out = bytearray(struct.pack("<8s6I", recipe.registry.XN_REGISTRY_MAGIC, 7, 2, 1, 0xffff, profile.id, 3))
        out += struct.pack("<8s32sII", name, source, nf + len(computed), 2 * nc + 1)
        out += profile.metadata()
        out += native_desc
        extra = bytearray()
        for d, payload in computed:
            out += d
            extra += payload
        for cy in [*cycles, *table, [NONE, recipe.MARKER, nc]]:
            out += struct.pack(f"<I{len(cy)}I", len(cy), *cy)
        z = zlib.compress(bytes(out), 6)
        blob = struct.pack("<8s4I", recipe.compact.MAGIC, 10, 2, len(z), len(out)) + z + planes + extra
        sha, crc, size = recipe.file_info(blob)
        path = RUN / "shards" / recipe.registry.catalog_shard_filename(sha)
        if not path.exists():
            tmp = path.with_suffix(".tmp")
            tmp.write_bytes(blob)
            tmp.replace(path)
        added = [v6.FRAME.unpack(d) for d, _ in computed]
        output = dict(sha256=sha, crc32=crc, bytes=size, registry=path.name, frames=nf + len(computed),
                      index_bytes=sum(4 * r[0] * r[1] for r in desc) + sum(4 * r[0] * r[1] for r in added))
        model = models[0].removeprefix("0x")
        with (RUN / "per-ref" / f"{ref}.oracle").open("w", encoding="ascii", newline="\n") as f:
            for c, cy in enumerate(cycles):
                for s, native in enumerate(cy):
                    m = table[c][s]
                    f.write(f"{model} {ref} {c} {s} {native} {m if m != NONE else -1}\n")
    return dict(ref=ref, status="done", models=models, native_sheet=authority[ref]["sha256"], native_frames=nf,
                frames_added=len(computed), interpolated_slots=sum(m != NONE for t in table for m in t),
                unsafe_pairs=unsafe, output=output)


def write_sheets(refs=None):
    p6110 = producer_6110()
    from palette_q3m_partners import Profile
    plan, cache = plan_db(), cache_db()
    (RUN / "shards").mkdir(exist_ok=True)
    (RUN / "per-ref").mkdir(exist_ok=True)
    pdb, _, fitting, _, partners = p6110.palette_data()

    def profiles(ref, source):
        row = pdb.execute("SELECT DISTINCT palette_bgra FROM resources WHERE resref=? AND canonical_sha256=?",
                          (ref, source)).fetchone()
        assert row is not None, (ref, source)
        return Profile(1, np.frombuffer(row[0], np.uint8), fitting, partners)
    authority = json.loads(AUTHORITY.read_bytes())["resources"]
    catalog = catalog_path()
    previous = {json.loads(p.read_bytes())["ref"]: json.loads(p.read_bytes())["output"]
                for p in (RUN_6110 / "per-shard").glob("*.json")}
    stats = collections.Counter()
    start = time.perf_counter()
    rows = plan.execute("SELECT resref,models FROM resources WHERE scope='monde' AND unique_pairs>0 ORDER BY resref")
    for ref, models in rows.fetchall():
        if refs is not None and ref not in refs:
            continue
        report = RUN / "per-ref" / f"{ref}.json"
        if report.exists():
            continue
        row = write_sheet(plan, cache, profiles, authority, catalog, ref, models.split(","))
        stats[row["status"]] += 1
        if row["status"] != "done":
            continue
        row["size_warnings"] = recipe.registry.sheet_size_warnings(row["output"]["frames"],
                                                                   row["output"]["index_bytes"])
        if row["size_warnings"]:
            stats["size_warnings"] += 1
            print(f"ALERTE taille {ref}: {'; '.join(row['size_warnings'])}", flush=True)
        if ref in previous:
            old = previous[ref]
            same = (old or {}).get("sha256") == (row["output"] or {}).get("sha256")
            stats["identical_to_6110_sheet" if same else "differs_from_6110_sheet"] += 1
        report.write_text(json.dumps(row, indent=1) + "\n", encoding="utf-8")
    with (RUN / "timing.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(phase="sheets", **stats, seconds=round(time.perf_counter() - start, 3))) + "\n")
    print(json.dumps(stats), flush=True)


def status():
    plan, cache = plan_db(), cache_db()
    cache.execute(f"ATTACH DATABASE '{PLAN.resolve().as_posix()}' AS plan")
    row = cache.execute("SELECT count(*), sum(r.left IS NOT NULL), sum(r.desc IS NULL AND r.left IS NOT NULL) "
                        "FROM plan.pairs p LEFT JOIN results r ON r.left=p.hd_left AND r.right=p.hd_right "
                        "WHERE p.in_scope=1").fetchone()
    origins = dict(cache.execute("SELECT origin,count(*) FROM results GROUP BY origin"))
    sheets = len(list((RUN / "per-ref").glob("*.json"))) if (RUN / "per-ref").exists() else 0
    needed = plan.execute("SELECT count(*) FROM resources WHERE scope='monde' AND unique_pairs>0").fetchone()[0]
    print(json.dumps(dict(pairs_in_scope=row[0], cached=row[1], cached_native=row[2], origins=origins,
                          sheets_written=sheets, sheets_needed=needed), indent=1))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("phase", choices=("harvest", "pairs", "sheets", "status"))
    cli.add_argument("--refs", nargs="+")
    cli.add_argument("--limit", type=int, help="pairs: first N representative resrefs only")
    args = cli.parse_args()
    RUN.mkdir(parents=True, exist_ok=True)
    chosen = set(args.refs) if args.refs else None
    {"harvest": harvest, "status": status}.get(args.phase, lambda: None)()
    if args.phase == "pairs":
        compute_pairs(chosen, args.limit)
    elif args.phase == "sheets":
        write_sheets(chosen)
