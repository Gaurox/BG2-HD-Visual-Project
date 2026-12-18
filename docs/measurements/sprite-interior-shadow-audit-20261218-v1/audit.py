"""Audit every stored HD frame and stock sprite BAM, including spatial groups."""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import csv
import ctypes
import hashlib
import json
import mmap
import os
from pathlib import Path
import struct
import sys
import time
import zlib

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))

GAME: Path
LIB: ctypes.CDLL
_BIFS = {}


class Counts(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in
                ("shadowPixels", "interiorPixels", "components", "largestComponent")]


def initialize(game, dll):
    global GAME, LIB
    GAME = Path(game)
    LIB = ctypes.CDLL(str(dll))
    LIB.audit_indices.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                  ctypes.POINTER(Counts), ctypes.c_void_p]
    LIB.audit_indices.restype = ctypes.c_int
    LIB.decode_bam_indices.argtypes = [
        ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_int,
        ctypes.c_int, ctypes.c_uint8, ctypes.c_void_p]
    LIB.decode_bam_indices.restype = ctypes.c_int


def analyze(indices, mask=False):
    height, width = indices.shape
    result = Counts()
    output = np.empty_like(indices) if mask else None
    if not LIB.audit_indices(indices.ctypes.data, width, height, ctypes.byref(result),
                             output.ctypes.data if output is not None else None):
        raise ValueError(f"unsupported frame extent {width}x{height}")
    return (result.shadowPixels, result.interiorPixels,
            result.components, result.largestComponent), output


def validate_resource_hash(raw, item):
    actual = hashlib.sha256(raw).hexdigest()
    if actual.lower() != item["sha256"].lower():
        raise ValueError(f"changed source: {item['resref']}")


def read_hd(item):
    raw = (GAME / item["registry"]).read_bytes()
    validate_resource_hash(raw, item)
    magic, envelope, scale, stored, logical = struct.unpack_from("<8s4I", raw)
    assert magic == b"IEECSZN\0" and envelope == 10 and scale == 2
    meta = zlib.decompress(raw[24:24 + stored])
    assert len(meta) == logical
    planes = memoryview(raw)[24 + stored:]
    magic, version, scale, resources, _, profile, rule = struct.unpack_from("<8s6I", meta)
    assert magic == b"IEECSXN\0" and version in (6, 7, 9) and resources == 1
    ref, source_sha, count, cycles_count = struct.unpack_from("<8s32sII", meta, 32)
    assert ref.rstrip(b"\0").decode() == item["resref"]
    if version == 6:
        # Older Character ramp profile stores neither a fixed palette nor
        # partner metadata; the native shader supplies the reserved alpha.
        assert (profile, rule) == (1, 1)
        kind, palette1, pos = 1, None, 80
    else:
        kind = struct.unpack_from("<I", meta, 80)[0]
        assert kind in (0, 1)
        palette1, pos = tuple(meta[88:91]), 2132
    frames, off = [], 0
    for _ in range(count):
        w, h, cx, cy, transparent, ic, flags, _, si = struct.unpack_from("<HHhhBBBBI", meta, pos)
        sf, fc = struct.unpack_from("<IB", meta, pos + 560)
        pos += 568
        extra = 0
        if version == 9:
            for _ in range(2):
                length, codec = struct.unpack_from("<IB", meta, pos)
                pos += 8
                extra += length
        assert transparent == 0 and ic in (0, 2) and flags in (0, 1)
        blob = planes[off:off + si]
        ip = zlib.decompress(blob) if ic == 2 else blob
        assert len(ip) == w * h * 4
        frames.append((-cx * 2, -cy * 2, np.frombuffer(ip, np.uint8).reshape(h * 2, w * 2)))
        off += si + sf + extra
    assert off == len(planes)
    cycles = []
    for _ in range(cycles_count):
        slots = struct.unpack_from("<I", meta, pos)[0]
        pos += 4
        cycles.append(struct.unpack_from(f"<{slots}I", meta, pos))
        pos += slots * 4
    assert pos == len(meta) and count == item["frame_count"]
    annex = []
    if cycles and len(cycles[-1]) == 3 and cycles[-1][:2] == (0xffff, 0xf30f):
        n = cycles[-1][2]
        assert len(cycles) == n * 2 + 1
        annex = cycles[n:2 * n]
        cycles = cycles[:n]
    return dict(item=item, frames=frames, cycles=cycles, annex=annex,
                profile=profile, version=version, native_kind=kind,
                shadow_bgr=palette1, source_sha256=source_sha.hex(), scale=2)


def bif_resource(item):
    name = item["source_bif"]
    if name not in _BIFS:
        stream = (GAME / name).open("rb")
        mapped = mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ)
        assert mapped[:8] == b"BIFFV1  "
        count, _, offset = struct.unpack_from("<III", mapped, 8)
        entries = {}
        for i in range(count):
            locator, start, size, kind, _ = struct.unpack_from("<IIIHH", mapped, offset + 16 * i)
            if kind == 1000:
                entries[locator & 0x3fff] = (start, size)
        _BIFS[name] = stream, mapped, entries
    _, mapped, entries = _BIFS[name]
    start, size = entries[item["locator"] & 0x3fff]
    return mapped[start:start + size]


def read_stock(item):
    raw = bif_resource(item)
    validate_resource_hash(raw, item)
    if raw[:4] == b"BAMC":
        expected = struct.unpack_from("<I", raw, 8)[0]
        raw = zlib.decompress(raw[12:])
        assert len(raw) == expected
    assert raw[:8] == b"BAM V1  "
    assert hashlib.sha256(raw).hexdigest().lower() == item["canonical_sha256"].lower()
    count, cycles_count, transparent = struct.unpack_from("<HBB", raw, 8)
    offset, palette_offset, lookup_offset = struct.unpack_from("<III", raw, 12)
    assert transparent == 0 and count == item["frame_count"]
    frames = []
    raw_pointer = ctypes.c_char_p(raw)
    for i in range(count):
        w, h, cx, cy, tagged = struct.unpack_from("<HHhhI", raw, offset + i * 12)
        if tagged & 0x80000000:
            start = tagged & 0x7fffffff
            indices = np.frombuffer(raw, np.uint8, w * h, start).reshape(h, w)
        else:
            indices = np.empty((h, w), np.uint8)
            if w and h and not LIB.decode_bam_indices(raw_pointer, len(raw), tagged,
                                                       w, h, transparent, indices.ctypes.data):
                raise ValueError(f"bad RLE {item['resref']}:{i}")
        frames.append((-cx, -cy, indices))
    cycles = []
    for i in range(cycles_count):
        slots, first = struct.unpack_from("<HH", raw, offset + 12 * count + 4 * i)
        cycles.append(struct.unpack_from(f"<{slots}H", raw, lookup_offset + first * 2))
    return dict(item=item, frames=frames, cycles=cycles, annex=[],
                profile=None, version=1, native_kind=None,
                shadow_bgr=tuple(raw[palette_offset + 4:palette_offset + 7]),
                source_sha256=item["canonical_sha256"], scale=1)


def pose_tuples(resources):
    # Prefer actual native cycle/slot selections, including the 30 fps annex.
    # If stock part cycles differ, enumerate both clamped and looping playback.
    poses, mismatch = set(), 0
    counts = [len(r["cycles"]) for r in resources]
    if len(set(counts)) > 1:
        mismatch += 1
    for cycle in range(max(counts, default=0)):
        per_part = []
        for r in resources:
            if not r["cycles"]:
                per_part.append(((), ()))
                continue
            selected = cycle if cycle < len(r["cycles"]) else 0
            native = r["cycles"][selected]
            annex = r["annex"][selected] if r["annex"] else ()
            per_part.append((native, annex))
        lengths = [len(native) for native, _ in per_part]
        unequal = len(set(lengths)) > 1
        mismatch += unequal
        for slot in range(max(lengths, default=0)):
            for loop in (False, True) if unequal else (False,):
                native_frames, intermediate = [], []
                for (native, annex), r in zip(per_part, resources):
                    if not native:
                        native_frames.append(0)
                        intermediate.append(0)
                        continue
                    i = slot % len(native) if loop else min(slot, len(native) - 1)
                    frame = native[i]
                    inter = annex[i] if i < len(annex) else 0xffff
                    native_frames.append(frame)
                    intermediate.append(inter if inter < len(r["frames"]) else frame)
                for pose in (tuple(native_frames), tuple(intermediate)):
                    if all(fi < len(r["frames"]) for fi, r in zip(pose, resources)):
                        poses.add(pose)
    return sorted(poses), int(mismatch)


def spatial_audit(resources, label):
    poses, mismatches = pose_tuples(resources)
    hits = [dict() for _ in resources]
    examined = [set() for _ in resources]
    total, affected, max_pixels, largest, skipped = 0, 0, 0, 0, 0
    worst_pose = None
    for pose in poses:
        frame_data = [r["frames"][fi] for r, fi in zip(resources, pose)]
        valid = [(x, y, a) for x, y, a in frame_data if a.size]
        if not valid:
            continue
        left = min(x for x, y, a in valid)
        top = min(y for x, y, a in valid)
        right = max(x + a.shape[1] for x, y, a in valid)
        bottom = max(y + a.shape[0] for x, y, a in valid)
        if right-left > 2048 or bottom-top > 2048:
            skipped += 1
            continue
        classes = np.zeros((bottom-top, right-left), np.uint8)
        for x, y, a in valid:
            dest = classes[y-top:y-top+a.shape[0], x-left:x-left+a.shape[1]]
            np.maximum(dest, np.minimum(a, 2), out=dest)
        counts, mask = analyze(classes, mask=True)
        for i, fi in enumerate(pose):
            examined[i].add(fi)
        total += counts[1]
        if not counts[1]:
            continue
        affected += 1
        largest = max(largest, counts[3])
        if counts[1] > max_pixels:
            max_pixels, worst_pose = counts[1], pose
        for i, (fi, (x, y, a)) in enumerate(zip(pose, frame_data)):
            if not a.size:
                continue
            region = mask[y-top:y-top+a.shape[0], x-left:x-left+a.shape[1]]
            n = int(np.count_nonzero(region & (a == 1)))
            if n:
                hits[i][fi] = max(hits[i].get(fi, 0), n)
    group = dict(group=label, resrefs=[r["item"]["resref"] for r in resources],
                 animation_ids=sorted(set(a for r in resources for a in r["item"]["animation_ids"])),
                 poses=len(poses), affected_poses=affected, total_interior_pixels=total,
                 max_interior_pixels=max_pixels, max_component_pixels=largest,
                 worst_pose=worst_pose, cycle_mismatches=mismatches, skipped_poses=skipped)
    return hits, examined, group


def summarize(resource, group_hits=None, examined=None):
    item = resource["item"]
    native = {i for cycle in resource["cycles"] for i in cycle if i < len(resource["frames"])}
    intermediate = {i for cycle in resource["annex"] for i in cycle
                    if i < len(resource["frames"])} - native
    individual, largest, shadow_frames, interior_components = {}, 0, 0, 0
    for i, (_, _, indices) in enumerate(resource["frames"]):
        counts, _ = analyze(indices)
        shadow_frames += bool(counts[0])
        if counts[1]:
            individual[i] = counts[1]
            largest = max(largest, counts[3])
            interior_components += counts[2]
    selected = individual
    if group_hits is not None:
        # A spatial pose is authoritative where the frame was actually used.
        # Unreferenced or unsupported group frames are still audited alone.
        selected = {i: n for i, n in individual.items() if i not in examined}
        selected.update(group_hits)
    affected = set(selected)
    worst = max(selected, key=selected.get, default=None)
    reachable = affected & (native | intermediate)
    worst_reachable = max(reachable, key=selected.get, default=None)
    return dict(id=item["id"], resref=item["resref"], sha256=item["sha256"],
                animation_ids=item["animation_ids"], owners=item.get("owners", []),
                source_sha256=resource["source_sha256"], version=resource["version"],
                profile=resource["profile"], native_kind=resource["native_kind"],
                scale=resource["scale"], shadow_bgr=resource["shadow_bgr"],
                frames=len(resource["frames"]), native_frames=len(native),
                intermediate_frames=len(intermediate), shadow_frames=shadow_frames,
                individual_affected_frames=len(individual),
                group_affected_frames=len(group_hits) if group_hits is not None else None,
                group_examined_frames=len(examined) if examined is not None else None,
                affected_frames=len(affected), affected_native=len(affected & native),
                affected_intermediate=len(affected & intermediate),
                affected_unused=len(affected - native - intermediate),
                affected_reachable=len(reachable),
                affected_native_indices=sorted(affected & native),
                affected_intermediate_indices=sorted(affected & intermediate),
                total_interior_pixels=sum(selected.values()),
                max_interior_pixels=selected.get(worst, 0), worst_frame=worst,
                max_reachable_pixels=selected.get(worst_reachable, 0),
                worst_reachable_frame=worst_reachable,
                individual_largest_component=largest,
                individual_components=interior_components)


def process(job):
    result = dict(job=job["id"], kind=job["kind"], resources=[], groups=[], errors=[])
    reader = read_hd if job["kind"] == "hd" else read_stock
    if job["spatial"]:
        try:
            resources = [reader(item) for item in job["items"]]
            hits, examined, group = spatial_audit(resources, job["label"])
            result["groups"].append(group)
            result["resources"] = [summarize(r, h, e) for r, h, e in zip(resources, hits, examined)]
        except Exception as error:
            result["errors"].append(dict(group=job["label"], error=repr(error)))
        return result
    for item in job["items"]:
        try:
            result["resources"].append(summarize(reader(item)))
        except Exception as error:
            result["errors"].append(dict(id=item["id"], resref=item["resref"], error=repr(error)))
    return result


def group_identity(ref):
    if ref.startswith(("MTANG", "MWYVG", "MDEMG")) and len(ref) >= 7 and ref[6] in "1234":
        return ref[:6] + "_" + ref[7:], int(ref[6]), 4
    if ref.startswith(("MDR1", "MDR2", "MDR3")) and len(ref) == 8 and ref[5] in "123456789":
        return ref[:5] + "_" + ref[6:], int(ref[5]), 9
    return None


def build_jobs(game):
    import run_creature_sprite_x2 as registry
    path = game / "iee-assets/creature-sprites/CreatureSprites-XN.catalog"
    catalog_sha = hashlib.sha256(path.read_bytes()).hexdigest()
    catalog = registry.read_sealed_catalog_index(path, catalog_sha)
    owners = {r["animation_id"]: r["owner"] for r in catalog["animations"]}
    associations = collections.defaultdict(list)
    for r in catalog["directory"]:
        associations[r["shard_index"]].append(r)
    hd = {}
    for leaf in catalog["shards"]:
        rows = associations[leaf["index"]]
        assert leaf["resource_count"] == 1 and len({r["resref"] for r in rows}) == 1
        aids = sorted({r["animation_id"] for r in rows})
        hd[leaf["index"]] = dict(id=leaf["index"], resref=rows[0]["resref"],
            registry=leaf["registry"], sha256=leaf["sha256"], frame_count=leaf["frame_count"],
            estimated=leaf["index_bytes"], animation_ids=aids, owners=sorted({owners[a] for a in aids}))

    hd_groups = collections.defaultdict(dict)
    for item in hd.values():
        for aid in item["animation_ids"]:
            group = group_identity(item["resref"]) if owners[aid] in (4, 5) else None
            if group:
                label, part, expected = group
                hd_groups[(aid, label, expected)][part] = item
    # One job per physical group of unique HD resources.
    unique_hd_groups = {}
    for (aid, label, expected), parts in sorted(hd_groups.items()):
        if len(parts) != expected:
            raise ValueError(f"incomplete HD spatial group: {aid} {label}")
        ids = tuple(parts[n]["id"] for n in range(1, expected+1))
        unique_hd_groups.setdefault(ids, f"{aid}/{label}")

    stock = {}
    with (ROOT / "sprite/index/sprite_resources.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            name = row["bam_resref"]
            aids = row["animation_ids"].split(";")
            stock[name] = dict(id=name, resref=name, source_bif=row["source_bif"],
                locator=int(row["locator"], 16), sha256=row["source_sha256"],
                canonical_sha256=row["canonical_sha256"],
                animation_ids=aids, frame_count=int(row["frame_count"]),
                estimated=int(row["native_pixel_count"]), owners=sorted({owners[a] for a in aids if a in owners}))
    native_groups = collections.defaultdict(dict)
    for item in stock.values():
        group = group_identity(item["resref"])
        if group:
            label, part, expected = group
            native_groups[(label, expected)][part] = item["id"]
    unique_stock_groups = {}
    incomplete_stock_groups = []
    for (label, expected), parts in sorted(native_groups.items()):
        if len(parts) == expected:
            ids = tuple(parts[n] for n in range(1, expected+1))
            unique_stock_groups[ids] = label
        else:
            incomplete_stock_groups.append(label)

    jobs = []
    for kind, members, groups in (("hd", hd, unique_hd_groups), ("stock", stock, unique_stock_groups)):
        grouped_ids = set()
        for ids, label in groups.items():
            if grouped_ids.intersection(ids):
                raise ValueError(f"overlapping spatial group: {label}")
            grouped_ids.update(ids)
            items = [members[i] for i in ids]
            jobs.append(dict(id=f"{kind}-group-{label}", kind=kind, spatial=True, label=label,
                             items=items, estimated=sum(i["estimated"] for i in items)))
        remaining = sorted((i for k, i in members.items() if k not in grouped_ids),
                           key=lambda i: (-i["estimated"], str(i["id"])))
        for n in range(0, len(remaining), 12):
            items = remaining[n:n+12]
            jobs.append(dict(id=f"{kind}-single-{n}", kind=kind, spatial=False, items=items,
                             estimated=sum(i["estimated"] for i in items)))
    jobs.sort(key=lambda j: -j["estimated"])
    info = dict(catalog_sha256=catalog_sha, hd_animations=sorted(owners),
                hd_resources=len(hd), hd_associations=len(catalog["directory"]),
                hd_frames=catalog["total_frames"], hd_spatial_groups=len(unique_hd_groups),
                stock_resources=len(stock), stock_frames=sum(i["frame_count"] for i in stock.values()),
                stock_spatial_groups=len(unique_stock_groups), incomplete_stock_groups=incomplete_stock_groups)
    return jobs, info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--dll", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=16)
    parser.add_argument("--plan-only", action="store_true")
    args = parser.parse_args()
    jobs, info = build_jobs(args.game)
    print(json.dumps(info, ensure_ascii=False), flush=True)
    if args.plan_only:
        return
    args.work.mkdir(exist_ok=True, parents=True)
    (args.work / "info.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    output = args.work / "results.jsonl"
    done = set()
    if output.exists():
        with output.open(encoding="utf-8") as stream:
            for line in stream:
                record = json.loads(line)
                if record["errors"]:
                    done.discard(record["job"])
                else:
                    done.add(record["job"])
    pending = [job for job in jobs if job["id"] not in done]
    print(f"jobs total={len(jobs)} done={len(done)} remaining={len(pending)}", flush=True)
    start = time.monotonic()
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.workers, initializer=initialize,
                                                initargs=(args.game, args.dll)) as pool, \
            output.open("a", encoding="utf-8") as stream:
        futures = {pool.submit(process, job): job["id"] for job in pending}
        for index, future in enumerate(concurrent.futures.as_completed(futures), len(done) + 1):
            record = future.result()
            stream.write(json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n")
            stream.flush()
            if record["errors"]:
                print("ERROR", record["job"], record["errors"], flush=True)
            if index % 20 == 0 or index == len(jobs):
                print(f"{index}/{len(jobs)} jobs; {time.monotonic()-start:.1f}s", flush=True)


if __name__ == "__main__":
    main()
