"""Construit le candidat AR0603 v4 a partir des deux pages v3 mesurees."""

import argparse
import json
import zlib
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation, find_objects, label

from build_water_route1_batch import parse_pvr, parse_standalone_tis, parse_wed, sha256_bytes
from mos_decode import decode_pvrz_page


RUNS = Path(__file__).resolve().parents[2] / "maps" / "AR0603" / "runs"
PREFIX = "ar0603-void-rim-alpha-20261214-v"
STRUCTURE = np.ones((3, 3), dtype=bool)
TARGETS = {(48, 34): (33, 211, 252), (49, 34): (2, 211, 252), (46, 36): (32, 213, 255)}


def isolated_points(tile, source_alpha):
    dark = tile[..., :3].sum(axis=-1) <= 6
    alpha = tile[..., 3]
    labels, _ = label(alpha < 250, structure=STRUCTURE)
    for index, (ys, xs) in enumerate(find_objects(labels), 1):
        if min(ys.start, xs.start, 256 - ys.stop, 256 - xs.stop) < 1:
            continue
        component = labels[ys, xs] == index
        if component.sum() > 2 or not dark[ys, xs][component].all() or alpha[ys, xs][component].min() != source_alpha:
            continue
        around = np.s_[ys.start - 1:ys.stop + 1, xs.start - 1:xs.stop + 1]
        expanded = labels[around] == index
        ring = binary_dilation(expanded, structure=STRUCTURE) & ~expanded
        if dark[around][ring].all():
            yield from ((int(x + xs.start), int(y + ys.start)) for y, x in np.argwhere(component))


def reassign_alpha(raw, width, offset, x, y, target_alpha):
    block = offset + ((y // 4) * (width // 4) + x // 4) * 16
    endpoints = list(raw[block:block + 2])
    shift = 3 * ((y % 4) * 4 + x % 4)
    indices = int.from_bytes(raw[block + 2:block + 8], "little")
    indices = (indices & ~(7 << shift)) | (endpoints.index(target_alpha) << shift)
    raw[block + 2:block + 8] = indices.to_bytes(6, "little")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--override", type=Path, required=True)
    args = ap.parse_args()
    target = RUNS / f"{PREFIX}4"
    if target.exists():
        raise FileExistsError(target)
    v3 = json.loads((RUNS / f"{PREFIX}3" / "report.json").read_text(encoding="utf-8"))
    expected_hashes = {p["name"]: p["output_sha256"] or p["source_sha256"] for p in v3["pages"]}
    snapshots = {name: (args.override / name).read_bytes() for name in expected_hashes}
    if {name: sha256_bytes(data) for name, data in snapshots.items()} != expected_hashes:
        raise ValueError("Les pages installees ne correspondent pas au v3")

    wed = parse_wed((args.override / "AR0603.WED").read_bytes())
    base = wed["layers"][0]["tis"]
    entries = parse_standalone_tis((args.override / f"{base}.TIS").read_bytes())["entries"]
    cells = {(c["x"], c["y"]): c for c in wed["cells"]}
    changes = {}
    for pos, (count, source_alpha, target_alpha) in TARGETS.items():
        cell = cells[pos]
        tile_id, = cell["primary"]
        page, tx, ty = entries[tile_id]
        aliases = {i for i, entry in enumerate(entries) if entry == entries[tile_id]}
        uses = [p for p, c in cells.items() if aliases.intersection(c["primary"])]
        if uses != [pos] or any(c["secondary"] in aliases for c in cells.values()) or not cell["flags"] & 2:
            raise ValueError(f"{pos}: usage WED inattendu")
        name = f"A0603{page:02}.PVRZ"
        changes.setdefault(name, []).append((pos, tx, ty, count, source_alpha, target_alpha))

    outputs = {}
    report = {"wed": "AR0603", "source": f"{PREFIX}3", "pages": []}
    for name, specs in sorted(changes.items()):
        packed = snapshots[name]
        raw, fmt, width, _, offset = parse_pvr(packed)
        if fmt != 11:
            raise ValueError(f"{name}: BC3 requis")
        decoded = np.asarray(decode_pvrz_page(packed))
        original = np.asarray(decode_pvrz_page((RUNS / f"{PREFIX}1" / "backup-installed" / name).read_bytes()))
        expected = decoded.copy()
        points_report = []
        for pos, tx, ty, count, source_alpha, target_alpha in specs:
            points = list(isolated_points(decoded[ty:ty + 256, tx:tx + 256], source_alpha))
            if len(points) != count:
                raise ValueError(f"{pos}: {len(points)} pixels mesures, {count} attendus")
            for x, y in points:
                px, py = tx + x, ty + y
                if not np.array_equal(decoded[py, px], original[py, px]):
                    raise ValueError(f"{pos} ({x},{y}): pixel different dans l'original")
                reassign_alpha(raw, width, offset, px, py, target_alpha)
                expected[py, px, 3] = target_alpha
            points_report.append({"cell": pos, "alpha_after": target_alpha,
                                  "tile_xy_alpha_before": [(x, y, int(decoded[ty + y, tx + x, 3]))
                                                           for x, y in points]})
        output = packed[:4] + zlib.compress(raw, 9)
        if not np.array_equal(np.asarray(decode_pvrz_page(output)), expected):
            raise ValueError(f"{name}: variation inattendue apres decodage")
        outputs[name] = output
        report["pages"].append({"name": name, "source_sha256": expected_hashes[name],
                                "output_sha256": sha256_bytes(output), "cells": points_report})

    target.mkdir()
    backup = target / "backup-installed"
    backup.mkdir()
    for name, data in outputs.items():
        (backup / name).write_bytes(snapshots[name])
        (target / name).write_bytes(data)
    report["pixels_changed"] = sum(len(c["tile_xy_alpha_before"]) for p in report["pages"] for c in p["cells"])
    (target / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{target}: {report['pixels_changed']} pixels, {len(outputs)} pages")


if __name__ == "__main__":
    main()
