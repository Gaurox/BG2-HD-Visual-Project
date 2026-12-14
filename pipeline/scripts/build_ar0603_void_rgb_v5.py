"""Restaure le noir x1 du vide le long du canal sud d'AR0603, en BC3."""

import argparse
import json
import struct
import zlib
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, binary_propagation

from build_water_route1_batch import parse_pvr, parse_standalone_tis, parse_wed, sha256_bytes
from build_ar0603_void_alpha_v4 import PREFIX, RUNS
from measure_liquid_void_alpha import CARDINALS, DIAGONALS, SENTINEL
from mos_decode import decode_pvrz_page


def load_pages(version):
    report = json.loads((RUNS / f"{PREFIX}{version}" / "report.json").read_text(encoding="utf-8"))
    return {p["name"]: p["output_sha256"] or p["source_sha256"] for p in report["pages"]}


def find_tiles(cells, entries):
    uses = defaultdict(list)
    for pos, cell in cells.items():
        for tile_id in cell["primary"]:
            uses[entries[tile_id]].append(pos)
        if cell["secondary"] != 0xFFFF:
            uses[entries[cell["secondary"]]].append(None)
    liquid = {p for p, c in cells.items() if c["flags"] & 2}
    vicinity = CARDINALS | DIAGONALS | {"self": (0, 0)}
    tiles = defaultdict(list)
    for pos, cell in cells.items():
        x, y = pos
        if not (26 <= x <= 39 and 40 <= y <= 49 and cell["count"] == 1):
            continue
        if not any((x + dx, y + dy) in liquid for dx, dy in vicinity.values()):
            continue
        entry = entries[cell["primary"][0]]
        page, tx, ty = entry
        if page != SENTINEL and uses[entry] == [pos]:
            tiles[f"A0603{page:02}.PVRZ"].append((x, y, tx, ty))
    return tiles


def native_void(cells, entries, size):
    source = RUNS.parent / "rendus-x1/tuiles-principales/AR0603-tuiles-principales-x1.png"
    with Image.open(source) as image:
        rgb = np.asarray(image.convert("RGB"))
    if rgb.shape[:2] != size:
        raise ValueError(f"Dimensions x1 inattendues: {rgb.shape}")
    black = ~rgb.any(axis=2)
    seeds = np.zeros_like(black)
    for (x, y), cell in cells.items():
        if cell["primary"] and entries[cell["primary"][0]][0] == SENTINEL:
            seeds[y * 64:(y + 1) * 64, x * 64:(x + 1) * 64] = True
    return binary_propagation(seeds & black, mask=black), sha256_bytes(source.read_bytes())


def restore_black(raw, width, offset, decoded, expected, tx, ty, void):
    tile = decoded[ty:ty + 256, tx:tx + 256]
    rgb_max = tile[..., :3].max(axis=2)
    allowed = void & (tile[..., 3] == 255) & (rgb_max <= 32)
    candidates = allowed & (rgb_max != 0)
    changed = skipped = 0
    for by, bx in np.argwhere(candidates.reshape(64, 4, 64, 4).any(axis=(1, 3))):
        ys, xs = slice(int(by) * 4, int(by) * 4 + 4), slice(int(bx) * 4, int(bx) * 4 + 4)
        mask = candidates[ys, xs]
        px, py = tx + xs.start, ty + ys.start
        color = offset + ((py // 4) * (width // 4) + px // 4) * 16 + 8
        c0, c1, indexes = struct.unpack_from("<HHI", raw, color)
        if c0 == 0 or c1 == 0:
            black_index = int(c0 != 0)
            for y, x in np.argwhere(mask):
                shift = 2 * int(4 * y + x)
                indexes = (indexes & ~(3 << shift)) | (black_index << shift)
            struct.pack_into("<I", raw, color + 4, indexes)
        elif allowed[ys, xs].all():
            raw[color:color + 8] = bytes(8)
        else:
            skipped += int(mask.sum())
            continue
        expected[py:py + 4, px:px + 4, :3][mask] = 0
        changed += int(mask.sum())
    return changed, skipped


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--override", type=Path, required=True)
    ap.add_argument("--run", action="store_true")
    args = ap.parse_args()
    target = RUNS / f"{PREFIX}5"
    if args.run and target.exists():
        raise FileExistsError(target)

    v3, v4 = load_pages(3), load_pages(4)
    expected_hashes = v3 | v4
    wed = parse_wed((args.override / "AR0603.WED").read_bytes())
    layer = wed["layers"][0]
    entries = parse_standalone_tis((args.override / f"{layer['tis']}.TIS").read_bytes())["entries"]
    cells = {(c["x"], c["y"]): c for c in wed["cells"]}
    tiles = find_tiles(cells, entries)
    void, source_hash = native_void(cells, entries, (layer["height"] * 64, layer["width"] * 64))
    outputs = {}
    snapshots = {}
    report = {"wed": "AR0603", "installed": f"{PREFIX}4", "base": f"{PREFIX}3",
              "native_rgb_sha256": source_hash, "pages": []}
    for name in sorted(tiles.keys() | v4.keys()):
        installed = (args.override / name).read_bytes()
        source_hash = sha256_bytes(installed)
        if source_hash != expected_hashes[name]:
            raise ValueError(f"{name}: SHA-256 installe inattendu")
        base = installed
        if name in v4:
            base = (RUNS / f"{PREFIX}4" / "backup-installed" / name).read_bytes()
            if sha256_bytes(base) != v3[name]:
                raise ValueError(f"{name}: sauvegarde v3 inattendue")
        raw, fmt, width, _, offset = parse_pvr(base)
        if fmt != 11:
            raise ValueError(f"{name}: BC3 requis")
        decoded = np.asarray(decode_pvrz_page(base))
        expected = decoded.copy()
        stats = []
        for x, y, tx, ty in tiles.get(name, []):
            mask = void[y * 64:(y + 1) * 64, x * 64:(x + 1) * 64].repeat(4, axis=0).repeat(4, axis=1)
            mask = binary_erosion(mask, border_value=1)
            changed, skipped = restore_black(raw, width, offset, decoded, expected, tx, ty, mask)
            if changed or skipped:
                stats.append({"cell": [x, y], "rgb_restored": changed, "mixed_block_skipped": skipped})

        rgb_changed = any(s["rgb_restored"] for s in stats)
        output = base[:4] + zlib.compress(raw, 9) if rgb_changed else base
        if rgb_changed and not np.array_equal(np.asarray(decode_pvrz_page(output)), expected):
            raise ValueError(f"{name}: variation inattendue apres decodage")
        if output != installed:
            snapshots[name], outputs[name] = installed, output
            report["pages"].append({"name": name, "source_sha256": source_hash,
                                    "output_sha256": sha256_bytes(output), "cells": stats})

    if args.run:
        target.mkdir()
        backup = target / "backup-installed"
        backup.mkdir()
        for name, output in outputs.items():
            (backup / name).write_bytes(snapshots[name])
            (target / name).write_bytes(output)
        (target / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
