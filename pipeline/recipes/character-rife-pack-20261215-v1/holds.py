"""2-slot hold fix for the 30 fps Character pack (same rule as the monster pack --holds, 2026-12-15).

A native frame held two slots (F,F then G) shows one native step at half speed: the pack only interpolated F->G,
so these cycles ran at ~15 fps. For each such hold (slots s, s+1):
  table[s] = q1 = midpoint(F, M)   native[s+1] = copy of M = midpoint(F, G)   table[s+1] = q3 = midpoint(M, G)
M is the pack result (pair-cache.sqlite). q1/q3 reuse the 6110 producer (Motion engine, fit, finish) on index
canvases, M decoded from its cached V7 encoding; both keep the F rectangle (M is cropped to F). Native copies are
written before the table frames, so the runtime does not flag them as intermediates. Holds of 3+ slots stay native
(pauses).

Phases (project root, same environment as produce.py):
  holds.py plan       detect holds on the pack plan (read-only on the game)
  holds.py quarters   compute q1/q3 (cache: RUN/quarters.sqlite)
  holds.py sheets     rewrite only the sheets that carry holds (RUN/shards, RUN/per-ref)
  holds.py catalog --base-catalog CAT   repoint the pack shards of CAT to the hold sheets
  holds.py status
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import functools
import importlib.util
import json
import sqlite3
import struct
import sys
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("charpack", Path(__file__).with_name("produce.py"))
pack = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pack)

import numpy as np  # noqa: E402

v6, recipe, compact = pack.v6, pack.recipe, pack.compact
RUN = ROOT / ".work/character-rife-pack-holds-20261215"
NONE = pack.NONE


def detect(task):
    """Worker: holds of one resref (pack rules: visible frames, closure cycles)."""
    ref, record, catalog = task
    p6110 = pack.producer_6110()
    _, _, frames, cycles, _, _ = p6110.source(Path(catalog), record)
    closure = p6110.inventory.closure
    keys = [f[3][:16] for f in frames]
    out = []
    for c, cy in enumerate(cycles):
        if len(cy) < 3:
            continue
        loop = closure(ref, c)
        following = cy[1:] + cy[:1] if loop else cy[1:]
        for s in range(len(cy) - 1):
            i = cy[s + 1]
            if keys[cy[s]] != keys[i] or s + 1 >= len(following):
                continue
            j = following[s + 1]
            if keys[j] == keys[i] or not frames[i][4] or not frames[j][4]:
                continue
            before = cy[s - 1] if s else (cy[-1] if loop else None)
            if before is not None and keys[before] == keys[i]:
                continue
            out.append((c, s, keys[i], keys[j], i, j))
    return ref, out


def db():
    RUN.mkdir(parents=True, exist_ok=True)
    d = sqlite3.connect(RUN / "holds.sqlite")
    d.execute("PRAGMA journal_mode=WAL")
    d.executescript("""
    CREATE TABLE IF NOT EXISTS holds(resref TEXT, cycle INTEGER, slot INTEGER, left BLOB, right BLOB,
      frame_left INTEGER, frame_right INTEGER, PRIMARY KEY(resref, cycle, slot));
    CREATE TABLE IF NOT EXISTS quarters(left BLOB, right BLOB, q INTEGER, desc BLOB, payload BLOB,
      PRIMARY KEY(left, right, q)) WITHOUT ROWID;
    """)
    return d


def plan():
    t0 = time.perf_counter()
    plan_db, cache = pack.plan_db(), pack.cache_db()
    authority = json.loads(pack.AUTHORITY.read_bytes())["resources"]
    catalog = pack.catalog_path()
    refs = [r for (r,) in plan_db.execute("SELECT resref FROM resources WHERE scope='monde' AND unique_pairs>0")]
    d = db()
    d.execute("DELETE FROM holds")
    stats = collections.Counter()
    with concurrent.futures.ProcessPoolExecutor(max_workers=16) as pool:
        futs = [pool.submit(detect, (ref, authority[ref], str(catalog))) for ref in refs]
        for n, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            ref, rows = fut.result()
            for c, s, l, r, i, j in rows:
                mid = cache.execute("SELECT desc FROM results WHERE left=? AND right=?", (l, r)).fetchone()
                if mid is None:
                    stats["midpoint_not_in_cache"] += 1
                    continue
                if mid[0] is None:
                    stats["midpoint_native"] += 1
                    continue
                d.execute("INSERT INTO holds VALUES(?,?,?,?,?,?,?)", (ref, c, s, l, r, i, j))
                stats["holds"] += 1
            stats["refs_with_holds"] += bool(rows)
            if n % 1000 == 0:
                print(f"plan {n}/{len(refs)} · {time.perf_counter() - t0:.0f} s", flush=True)
    d.commit()
    stats["unique_hold_pairs"] = d.execute("SELECT count(*) FROM (SELECT DISTINCT left,right FROM holds)").fetchone()[0]
    stats["refs_scanned"] = len(refs)
    (RUN / "plan-summary.json").write_text(json.dumps(dict(stats, seconds=round(time.perf_counter() - t0, 1)),
                                                      indent=1) + "\n", encoding="utf-8")
    print(json.dumps(stats, indent=1))


def decode_cached(desc, payload):
    row = v6.FRAME.unpack(desc)
    w, h = row[:2]
    n1, c1, n2, c2 = row[8], row[5], row[266], row[267]
    I = payload[:n1]
    I = zlib.decompress(I) if c1 == 2 else I
    I = np.frombuffer(I, np.uint8).reshape(2 * h, 2 * w)
    if n2:
        F = payload[n1:n1 + n2]
        F = np.frombuffer(zlib.decompress(F) if c2 == 2 else F, np.uint8).reshape(I.shape)
    else:
        F = np.zeros_like(I)
    return (tuple(row[:5]), I, F, b"", True)


def quarters():
    import torch
    p6110 = pack.producer_6110()
    d, cache = db(), pack.cache_db()
    done = set(d.execute("SELECT left,right,q FROM quarters"))
    todo = collections.defaultdict(list)
    seen = set()
    for ref, l, r, i, j in d.execute("SELECT resref,left,right,frame_left,frame_right FROM holds ORDER BY resref"):
        if (l, r) in seen:
            continue
        seen.add((l, r))
        if (l, r, 1) not in done or (l, r, 3) not in done:
            todo[ref].append((l, r, i, j))
    print(f"{sum(map(len, todo.values()))} tenues à calculer sur {len(todo)} resrefs", flush=True)
    authority = json.loads(pack.AUTHORITY.read_bytes())["resources"]
    catalog = pack.catalog_path()
    _, _, fitting, colors, _ = p6110.palette_data()
    fit = p6110.Fit(fitting)
    lut = torch.from_numpy(colors).to(device="cuda", dtype=torch.float32).div_(255)
    engines = {}
    pool = concurrent.futures.ThreadPoolExecutor(max_workers=8)
    stats = collections.Counter()
    start = time.perf_counter()

    def submit(left, right):
        size, ox, oy, box = p6110.pair_geometry(left[0], right[0])
        if size == 320:
            size, ox, oy = 384, ox + 32, oy + 32
            box = tuple(slice(s.start + 32, s.stop + 32) for s in box)
        if size not in engines:
            engines[size] = p6110.Motion(size, lut)
        a, b = p6110.make_canvas(left, size, ox, oy), p6110.make_canvas(right, size, ox, oy)
        sy, sx = box
        mid = engines[size].run(a, b, box)
        w, h, x, y, _ = left[0]
        px, py = ox - 2 * x - sx.start, oy - 2 * y - sy.start
        region = (slice(py, py + 2 * h), slice(px, px + 2 * w))
        stats["canvas_pixels"] += size * size
        return left[0], pool.submit(p6110.finish, fit, colors, left, (a[0][sy, sx], a[1][sy, sx]),
                                    (b[0][sy, sx], b[1][sy, sx]), region, mid)
    try:
        for n, ref in enumerate(sorted(todo), 1):
            _, _, frames, _, _, _ = p6110.source(catalog, authority[ref])
            rows = []
            for l, r, i, j in todo[ref]:
                F, G = frames[i], frames[j]
                assert (F[3][:16], G[3][:16]) == (l, r), (ref, i, j)
                desc, payload = cache.execute("SELECT desc,payload FROM results WHERE left=? AND right=?",
                                              (l, r)).fetchone()
                M = decode_cached(desc, payload)
                assert M[0] == F[0], (ref, i, M[0], F[0])
                for q, (a, b) in ((1, (F, M)), (3, (M, G))):
                    geometry, task = submit(a, b)
                    rows.append((l, r, q, geometry, task))
            out = []
            for l, r, q, geometry, task in rows:
                encoded = task.result()
                dd, pp = (None, None) if encoded is None else pack.encode(geometry, encoded)
                stats["quarter_native" if encoded is None else "quarter"] += 1
                out.append((l, r, q, dd, pp))
            d.executemany("INSERT OR REPLACE INTO quarters VALUES(?,?,?,?,?)", out)
            d.commit()
            if n % 100 == 0 or n == len(todo):
                print(f"{n}/{len(todo)} · {ref} · {stats['quarter'] + stats['quarter_native']} quarts · "
                      f"{time.perf_counter() - start:.1f} s", flush=True)
    finally:
        pool.shutdown()
        with (RUN / "timing.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(dict(phase="quarters", **stats, seconds=round(time.perf_counter() - start, 3))) + "\n")


def write_sheet(plan_db, cache, d, profiles, authority, catalog, ref, models):
    native_blob = (catalog.parent / Path(authority[ref]["registry"]).name).read_bytes()
    assert recipe.file_info(native_blob)[0] == authority[ref]["sha256"], ref
    meta, planes = compact.expand_metadata(native_blob)
    name, source, nf, nc = struct.unpack_from("<8s32sII", meta, 32)
    desc, keys, used = pack.native_frame_keys(meta, planes)
    assert used == len(planes)
    native_desc = meta[80:80 + nf * v6.FRAME_BYTES]
    cycles, pos = [], 80 + nf * v6.FRAME_BYTES
    for _ in range(nc):
        size, = struct.unpack_from("<I", meta, pos)
        cycles.append(list(struct.unpack_from(f"<{size}I", meta, pos + 4)))
        pos += 4 + 4 * size
    slots, order = pack.slot_pairs(plan_db, ref)
    pair_keys = {p: l + r for p, l, r in plan_db.execute(
        "SELECT pair_id,hd_left,hd_right FROM pairs WHERE pair_id IN (SELECT pair_id FROM slots WHERE resref=?)",
        (ref,))}
    for (c, s), pid in slots.items():
        cy = cycles[c]
        assert pair_keys[pid] == keys[cy[s]] + keys[cy[(s + 1) % len(cy)]], (ref, c, s)
    computed, native_cycles, hold_slot = [], [list(c) for c in cycles], {}
    stats = collections.Counter()
    # x2 decoded index limit (writer and DLL): drop holds that would exceed it.
    budget = int(recipe.registry.maximum_registry_bytes(2) * 0.98) - sum(4 * r[0] * r[1] for r in desc)
    first_slot = {}
    for (c, s), pid in slots.items():
        first_slot.setdefault(pid, (c, s))
    budget -= sum(4 * desc[cycles[c][s]][0] * desc[cycles[c][s]][1] for (c, s) in first_slot.values())
    rows = []
    for c, s, l, r, i in d.execute("SELECT cycle,slot,left,right,frame_left FROM holds WHERE resref=? "
                                   "ORDER BY cycle,slot", (ref,)).fetchall():
        cost = 3 * 4 * desc[i][0] * desc[i][1]
        if cost > budget:
            stats["holds_dropped_index_limit"] += 1
            continue
        budget -= cost
        rows.append((c, s, l, r))
    for c, s, l, r in rows:
        mid = cache.execute("SELECT desc,payload FROM results WHERE left=? AND right=?", (l, r)).fetchone()
        qs = {q: (dd, pp) for q, dd, pp in d.execute("SELECT q,desc,payload FROM quarters WHERE left=? AND right=?",
                                                     (l, r))}
        if mid is None or mid[0] is None or set(qs) != {1, 3}:
            stats["hold_skipped"] += 1
            continue
        native_cycles[c][s + 1] = nf + len(computed)
        computed.append(tuple(mid))
        hold_slot[(c, s)], hold_slot[(c, s + 1)] = qs[1], qs[3]
        stats["holds_applied"] += 1
    copies = len(computed)
    index_of, missing = {}, 0
    used = {p for cs, p in slots.items() if cs not in hold_slot}
    needed = [pid for pid in order if pid in used]
    for pid in needed:
        key = pair_keys[pid]
        row = cache.execute("SELECT desc,payload FROM results WHERE left=? AND right=?", (key[:16], key[16:])).fetchone()
        if row is None:
            missing += 1
        elif row[0] is not None:
            index_of[pid] = nf + len(computed)
            computed.append(tuple(row))
    if missing:
        return dict(ref=ref, status="missing-pairs", missing_pairs=missing)
    table = [[NONE] * len(cy) for cy in cycles]
    for (c, s), pid in slots.items():
        if (c, s) not in hold_slot:
            table[c][s] = index_of.get(pid, NONE)
    for (c, s), (dd, pp) in sorted(hold_slot.items()):
        if dd is not None:
            table[c][s] = nf + len(computed)
            computed.append((dd, pp))
    profile = profiles(ref, source.hex())
    out = bytearray(struct.pack("<8s6I", recipe.registry.XN_REGISTRY_MAGIC, 7, 2, 1, 0xffff, profile.id, 3))
    out += struct.pack("<8s32sII", name, source, nf + len(computed), 2 * nc + 1)
    out += profile.metadata()
    out += native_desc
    extra = bytearray()
    for dd, pp in computed:
        out += dd
        extra += pp
    for cy in [*native_cycles, *table, [NONE, recipe.MARKER, nc]]:
        out += struct.pack(f"<I{len(cy)}I", len(cy), *cy)
    z = zlib.compress(bytes(out), 6)
    blob = struct.pack("<8s4I", recipe.compact.MAGIC, 10, 2, len(z), len(out)) + z + planes + extra
    sha, crc, size = recipe.file_info(blob)
    path = RUN / "shards" / recipe.registry.catalog_shard_filename(sha)
    if not path.exists():
        path.with_suffix(".tmp").write_bytes(blob)
        path.with_suffix(".tmp").replace(path)
    added = [v6.FRAME.unpack(dd) for dd, _ in computed]
    output = dict(sha256=sha, crc32=crc, bytes=size, registry=path.name, frames=nf + len(computed),
                  index_bytes=sum(4 * r[0] * r[1] for r in desc) + sum(4 * r[0] * r[1] for r in added))
    model = models[0].removeprefix("0x")
    with (RUN / "per-ref" / f"{ref}.oracle").open("w", encoding="ascii", newline="\n") as f:
        for c, cy in enumerate(native_cycles):
            for s, native in enumerate(cy):
                m = table[c][s]
                f.write(f"{model} {ref} {c} {s} {native} {m if m != NONE else -1}\n")
    return dict(ref=ref, status="done", models=models, native_frames=nf, native_copies=copies,
                frames_added=len(computed), interpolated_slots=sum(m != NONE for t in table for m in t),
                output=output, **stats)


def sheets():
    p6110 = pack.producer_6110()
    from palette_q3m_partners import Profile
    plan_db, cache, d = pack.plan_db(), pack.cache_db(), db()
    (RUN / "shards").mkdir(exist_ok=True)
    (RUN / "per-ref").mkdir(exist_ok=True)
    pdb, _, fitting, _, partners = p6110.palette_data()

    def profiles(ref, source):
        row = pdb.execute("SELECT DISTINCT palette_bgra FROM resources WHERE resref=? AND canonical_sha256=?",
                          (ref, source)).fetchone()
        assert row is not None, (ref, source)
        return Profile(1, np.frombuffer(row[0], np.uint8), fitting, partners)
    authority = json.loads(pack.AUTHORITY.read_bytes())["resources"]
    catalog = pack.catalog_path()
    models = dict(plan_db.execute("SELECT resref,models FROM resources"))
    stats = collections.Counter()
    start = time.perf_counter()
    for (ref,) in d.execute("SELECT DISTINCT resref FROM holds ORDER BY resref").fetchall():
        report = RUN / "per-ref" / f"{ref}.json"
        if report.exists():
            continue
        row = write_sheet(plan_db, cache, d, profiles, authority, catalog, ref, models[ref].split(","))
        stats[row["status"]] += 1
        old = json.loads((pack.RUN / "per-ref" / f"{ref}.json").read_bytes())["output"]
        row["pack_sheet_sha256"] = old["sha256"]
        if row["status"] == "done":
            row["size_warnings"] = recipe.registry.sheet_size_warnings(row["output"]["frames"],
                                                                       row["output"]["index_bytes"])
            if row["size_warnings"]:
                stats["size_warnings"] += 1
                print(f"ALERTE taille {ref}: {'; '.join(row['size_warnings'])}", flush=True)
        report.write_text(json.dumps(row, indent=1) + "\n", encoding="utf-8")
        if sum(stats.values()) % 250 == 0:
            print(f"sheets {dict(stats)} · {time.perf_counter() - start:.0f} s", flush=True)
    with (RUN / "timing.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps(dict(phase="sheets", **stats, seconds=round(time.perf_counter() - start, 3))) + "\n")
    print(json.dumps(stats), flush=True)


def catalog(base):
    """Patch a sealed catalog: every shard carrying a pack sheet that got a hold sheet is repointed to it."""
    import hashlib
    registry = recipe.registry
    base = Path(base)
    base_sha = hashlib.sha256(base.read_bytes()).hexdigest().upper()
    cat = registry.read_sealed_catalog_index(base, base_sha)
    new_of, oracle = {}, []
    for path in sorted((RUN / "per-ref").glob("*.json")):
        row = json.loads(path.read_bytes())
        if row["status"] != "done" or row["output"]["sha256"] == row["pack_sheet_sha256"]:
            continue
        out = row["output"]
        assert recipe.file_info((RUN / "shards" / out["registry"]).read_bytes()) == (out["sha256"], out["crc32"],
                                                                                      out["bytes"])
        new_of[row["pack_sheet_sha256"]] = out
        oracle += (RUN / "per-ref" / f"{row['ref']}.oracle").read_text(encoding="ascii").splitlines()
    shards, changed = [dict(s) for s in cat["shards"]], 0
    for s in shards:
        out = new_of.get(s["sha256"])
        if out:
            assert s["resource_count"] == 1
            s.update(sha256=out["sha256"], crc32=out["crc32"], frame_count=out["frames"],
                     index_bytes=out["index_bytes"], registry_bytes=out["bytes"],
                     registry="iee-assets/creature-sprites/" + out["registry"])
            changed += 1
    found = {s["sha256"] for s in shards}
    unmatched = [k for k, o in new_of.items() if o["sha256"] not in found]
    assert not unmatched, f"{len(unmatched)} hold sheets have no pack shard in the base catalog"
    components = [dict(c) for c in cat["components"]]
    for comp in components:
        part = shards[comp["shard_start"]:comp["shard_start"] + comp["shard_count"]]
        comp["digest"] = registry.catalog_component_digest(cat["scale"],
                                                           [registry.catalog_shard_entry_bytes(s, None) for s in part])
        for key in ("frame_count", "index_bytes", "registry_bytes"):
            comp[key] = sum(int(s[key]) for s in part)
    result = registry.write_registry_catalog_index(RUN / "CreatureSprites-XN.catalog", cat["scale"], cat["animations"],
                                                   components, shards, cat["directory"],
                                                   [c["digest"] for c in components], {})
    registry.read_sealed_catalog_index(RUN / "CreatureSprites-XN.catalog", result["sha256"])
    (RUN / "probe-oracle.txt").write_text("\n".join(oracle) + "\n", encoding="ascii")
    summary = dict(parent_catalog=str(base), parent_catalog_sha256=base_sha, catalog_sha256=result["sha256"],
                   hold_sheets=len(new_of), rebuilt_shards=changed, oracle_rows=len(oracle))
    (RUN / "catalog.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=1))


def status():
    d = db()
    print(json.dumps(dict(
        holds=d.execute("SELECT count(*) FROM holds").fetchone()[0],
        hold_pairs=d.execute("SELECT count(*) FROM (SELECT DISTINCT left,right FROM holds)").fetchone()[0],
        quarters=d.execute("SELECT count(*) FROM quarters").fetchone()[0],
        sheets=len(list((RUN / "per-ref").glob("*.json"))) if (RUN / "per-ref").exists() else 0), indent=1))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("phase", choices=("plan", "quarters", "sheets", "catalog", "status"))
    cli.add_argument("--base-catalog", help="catalog: sealed catalog to patch (e.g. the monster holds catalog)")
    a = cli.parse_args()
    if a.phase == "catalog":
        catalog(a.base_catalog)
    else:
        {"plan": plan, "quarters": quarters, "sheets": sheets, "status": status}[a.phase]()
