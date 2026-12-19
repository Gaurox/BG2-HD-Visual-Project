"""Screen current family routes for newly introduced isolated light texels."""
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

import recalage as patch

REFERENCE_PALETTE = None


def initialize():
    global REFERENCE_PALETTE
    from creature_interp_30fps import Palettes
    REFERENCE_PALETTE = Palettes().character


def light_mask(frame, profile, palette):
    indices = frame["I"]
    rgb = profile.decode(indices, frame["F"], palette)
    return (profile.classes[indices] >= (3 if profile.kind == 0 else 4)) & (
        rgb.min(axis=2) >= 190) & (rgb.max(axis=2) - rgb.min(axis=2) <= 42)


def place_mask(source, target, mask):
    """Place native light pixels in the intermediate's native rectangle."""
    _, _, sx, sy, _ = source["geometry"]
    w, h, tx, ty, _ = target["geometry"]
    dx, dy = 2 * (tx - sx), 2 * (ty - sy)
    out = np.zeros((2 * h, 2 * w), bool)
    x0, y0 = max(0, dx), max(0, dy)
    x1, y1 = min(2 * w, dx + mask.shape[1]), min(2 * h, dy + mask.shape[0])
    if x0 < x1 and y0 < y1:
        out[y0:y1, x0:x1] = mask[y0-dy:y1-dy, x0-dx:x1-dx]
    return out


def check_slot(frames, profile, palette, left, right, middle):
    a, b, m = (frames[i] for i in (left, right, middle))
    if not all(x["I"].size for x in (a, b, m)):
        return 0, 0
    def codes(f):
        return f["I"].astype(np.uint16) * 32 + f["F"]

    middle_codes = codes(m)
    new = ~np.isin(middle_codes, np.union1d(codes(a), codes(b)))
    bright = light_mask(m, profile, palette)
    native_light = (place_mask(a, m, light_mask(a, profile, palette)) |
                    place_mask(b, m, light_mask(b, profile, palette)))
    # Keep only isolated 1–4 texel light components absent near both native poses.
    # A two-texel distance tolerates one logical pixel of native motion.
    labels, _ = ndi.label(bright, structure=np.ones((3, 3), bool))
    sizes = np.bincount(labels.ravel())
    isolated = bright & (sizes[labels] <= 4)
    new_light = isolated & new & ~ndi.maximum_filter(native_light, size=5)
    return int((bright & new).sum()), int(new_light.sum())


def audit_sheet(task):
    source, root, owners, animations, max_slots = task
    row = dict(sha256=source["sha256"], owners=owners, animations=animations)
    try:
        path = root / Path(source["registry"]).name
        row["ref"] = path.name
        # V6 has no partner annex; the existing C recipe targets V7/V9.
        metadata, _ = patch.compact.expand_metadata(path.read_bytes())
        version = int.from_bytes(metadata[8:12], "little")
        row["version"] = version
        if version not in (7, 9):
            row["status"] = "legacy_version"
            return row
        res = patch.load_leaf(path, source["sha256"])
        row["ref"] = res["resref"]
        cycles = res["cycles"]
        if not cycles or cycles[-1][:2] != [patch.NONE, 0xF30F]:
            row["status"] = "no_annex"
            return row
        n = cycles[-1][2]
        stock, count = patch.native_cycles(res)
        assert len(stock) == n
        pairs = []
        for seq, (base, active, mids) in enumerate(zip(stock, cycles[:n], cycles[n:2*n])):
            for slot, mid in enumerate(mids):
                if mid == patch.NONE:
                    continue
                left, right = base[slot], base[(slot+1) % len(base)]
                if slot+1 < len(base) and active[slot+1] != right and slot+2 < len(base):
                    right = base[slot+2]
                if min(left, right) < 0 or max(left, right) >= count:
                    continue
                pairs.append((seq, slot, left, right, mid))
        total = len(pairs)
        if max_slots and total > max_slots:
            pairs = [pairs[i] for i in np.linspace(0, total-1, max_slots, dtype=int)]
        profile = res["profile"]
        palette = profile.source[:, 2::-1] if profile.kind == 0 else REFERENCE_PALETTE
        counts = Counter()
        examples = []
        for seq, slot, left, right, mid in pairs:
            bright, isolated = check_slot(res["frames"], profile, palette, left, right, mid)
            counts["bright_texels"] += bright
            counts["bright_slots"] += bright > 0
            counts["isolated_texels"] += isolated
            counts["isolated_slots"] += isolated > 0
            if isolated:
                examples.append((isolated, seq, slot, mid))
        row.update(status="audited", available_slots=total, sampled_slots=len(pairs),
                   palette_kind=profile.kind, examples=sorted(examples, reverse=True)[:5], **counts)
    except Exception as exc:
        row.update(status="error", error=f"{type(exc).__name__}: {exc}")
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--all-sheets-for", nargs="+", type=int, default=[],
                        help="Screen every distinct sheet of the specified owners only.")
    args = parser.parse_args()
    catalog = args.catalog.resolve(strict=True)
    sha = hashlib.sha256(catalog.read_bytes()).hexdigest().upper()
    data = patch.reg.read_sealed_catalog_index(catalog, sha)
    owner_by_id = {a["animation_id"]: a["owner"] for a in data["animations"]}
    routes = defaultdict(list)
    memberships = defaultdict(set)
    for r in data["directory"]:
        routes[r["animation_id"]].append(r)
        memberships[r["shard_index"]].add(r["animation_id"])
    selected = set()
    for animation, entries in routes.items():
        owner = owner_by_id[animation]
        if args.all_sheets_for and owner not in args.all_sheets_for:
            continue
        # Exhaust the small independent families, plus the 31 requested animations.
        if args.all_sheets_for or owner in {9, 10, 11, 12, 13, 14, 15}:
            selected.update(r["shard_index"] for r in entries)
        else:
            # Every animation is represented; prefer body/movement/action sheets.
            ranked = sorted(entries, key=lambda r: (
                not r["resref"].endswith(("G1", "WK", "G11", "SD")),
                r["resref"].startswith(("W", "A")),
                r["resref"]))
            selected.update(r["shard_index"] for r in ranked[:2])
    tasks = []
    for si in sorted(selected):
        animations = sorted(memberships[si])
        owners = sorted({owner_by_id[a] for a in animations})
        tasks.append((data["shards"][si], catalog.parent, owners, animations,
                      0 if set(owners) <= {9, 10, 11, 12, 13, 14, 15} else 16))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    print(f"{len(tasks)} physical sheets from {len(routes)} animation IDs", flush=True)
    with ProcessPoolExecutor(max_workers=5, initializer=initialize) as pool, args.out.open("w", encoding="utf-8") as out:
        for number, row in enumerate(pool.map(audit_sheet, tasks, chunksize=4), 1):
            out.write(json.dumps(row) + "\n")
            if number % 50 == 0:
                out.flush()
                print(number, len(tasks), flush=True)
    print(sha, args.out, flush=True)


if __name__ == "__main__":
    main()
