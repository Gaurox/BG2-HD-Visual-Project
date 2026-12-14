"""Mesure alpha BC3 des primaires x4 voisines du vide. TSV sur stdout, bilan sur stderr."""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from build_water_route1_batch import parse_pvr, parse_standalone_tis, parse_wed, sha256_bytes
from mos_decode import decode_pvrz_page
from seal_liquid_void_rim_alpha import SENTINEL


CORE = 256
PADDING = 4
BLOCK = 4
PADDED = CORE + 2 * PADDING
LAST_BLOCK = PADDED // BLOCK - 1
CARDINALS = {"L": (-1, 0), "R": (1, 0), "T": (0, -1), "B": (0, 1)}
DIAGONALS = {"TL": (-1, -1), "TR": (1, -1), "BL": (-1, 1), "BR": (1, 1)}


def near_edges(bx, by):
    horizontal = "L" if bx < 2 else "R" if bx > LAST_BLOCK - 2 else ""
    vertical = "T" if by < 2 else "B" if by > LAST_BLOCK - 2 else ""
    return horizontal, vertical


def measure_tile(tile, neighbors, identity, origin, writer, totals, max_lum, min_inner_alpha):
    rgb_sum = tile[..., :3].sum(axis=-1, dtype=np.uint16)
    alpha = tile[..., 3]
    shape = (LAST_BLOCK + 1, BLOCK, LAST_BLOCK + 1, BLOCK)
    block_max_rgb_sum = rgb_sum.reshape(shape).max(axis=(1, 3))
    block_min_alpha = alpha.reshape(shape).min(axis=(1, 3))
    tx, ty = origin
    cell_x, cell_y = identity[:2]
    totals["primaires_mesurees"] += 1

    for by, bx in np.argwhere(block_min_alpha < 250):
        horizontal, vertical = near_edges(bx, by)
        sides = [side for side in (horizontal, vertical) if side in neighbors]
        corner = vertical + horizontal
        diagonal = corner if horizontal and vertical and corner in neighbors else ""
        block_rgb_max = int(block_max_rgb_sum[by, bx])
        mixed = block_rgb_max > 3 * max_lum
        side_checks = []
        rim_rejected = False
        for side in sides:
            dx, dy = CARDINALS[side]
            inner_x = bx if dx == 0 else (2 if dx < 0 else LAST_BLOCK - 2)
            inner_y = by if dy == 0 else (2 if dy < 0 else LAST_BLOCK - 2)
            inner_alpha = int(block_min_alpha[inner_y, inner_x])
            inner_low = inner_alpha < min_inner_alpha
            rim_rejected |= mixed or inner_low
            reasons = [reason for reason, failed in (("RGB", mixed), ("alpha_interieur", inner_low)) if failed]
            side_checks.append(f"{side}:{inner_alpha}:{'+'.join(reasons) or 'eligible'}")

        start_x, start_y = bx * BLOCK, by * BLOCK
        for dy, dx in np.argwhere(alpha[start_y:start_y + BLOCK, start_x:start_x + BLOCK] < 250):
            px, py = start_x + dx, start_y + dy
            x, y = px - PADDING, py - PADDING
            padding = not (0 <= x < CORE and 0 <= y < CORE)
            black = rgb_sum[py, px] <= 3 * max_lum
            totals["pixels_alpha_lt_250"] += 1
            totals["pixels_noirs_alpha_lt_250"] += int(black)
            totals["a_pixels_bord_dans_bloc_ecarte"] += int(rim_rejected)
            totals["b_pixels_noirs_interieurs"] += int(black and not horizontal and not vertical)
            totals["c_pixels_coin_diagonale_sans_cote_vide"] += int(bool(diagonal) and not sides)
            r, g, b, a = tile[py, px]
            writer.writerow((*identity, x, y, tx + x, ty + y, cell_x * CORE + x, cell_y * CORE + y,
                             r, g, b, a, int(black), int(padding), bx, by, block_rgb_max,
                             ",".join(side_checks), diagonal))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--override", type=Path, required=True)
    parser.add_argument("--wed", default="AR0603")
    parser.add_argument("--slot-bits", type=lambda value: int(value, 0), default=2)
    parser.add_argument("--max-lum", type=float, default=2.0)
    parser.add_argument("--min-inner-alpha", type=int, default=240)
    args = parser.parse_args()

    wed_path = args.override / f"{args.wed.upper()}.WED"
    wed_data = wed_path.read_bytes()
    wed = parse_wed(wed_data)
    base = wed["layers"][0]["tis"]
    tis_path = args.override / f"{base}.TIS"
    tis_data = tis_path.read_bytes()
    entries = parse_standalone_tis(tis_data)["entries"]
    cells = {(cell["x"], cell["y"]): cell for cell in wed["cells"]}
    voids = {pos for pos, cell in cells.items()
             if cell["primary"] and all(entries[i][0] == SENTINEL for i in cell["primary"])}
    by_page = defaultdict(list)
    measured_cells = set()
    for (x, y), cell in cells.items():
        if not cell["flags"] & args.slot_bits:
            continue
        neighbors = {}
        for direction, (dx, dy) in (CARDINALS | DIAGONALS).items():
            pos = x + dx, y + dy
            if pos in voids:
                neighbors[direction] = "sentinelle"
            elif pos not in cells:
                neighbors[direction] = "hors_carte"
        if not neighbors:
            continue
        for frame, tile_id in enumerate(cell["primary"]):
            page, tx, ty = entries[tile_id]
            if page != SENTINEL:
                measured_cells.add((x, y))
                by_page[page].append((x, y, frame, tile_id, tx, ty, neighbors))

    if not by_page:
        parser.exit(1, f"{wed_path.name}: aucune primaire liquide voisine du vide (bits {args.slot_bits:#x})\n")

    writer = csv.writer(sys.stdout, delimiter="\t", lineterminator="\n")
    writer.writerow(("cellule_x", "cellule_y", "frame", "tuile_tis", "page", "voisins_vides",
                     "tuile_x", "tuile_y", "page_x", "page_y", "carte_x4_x", "carte_x4_y",
                     "r", "g", "b", "alpha", "noir", "padding", "bloc_x", "bloc_y",
                     "bloc_max_somme_rgb", "cote_alpha_min_bloc_interieur_motif", "diagonale"))
    totals = Counter(dict.fromkeys(("primaires_mesurees", "pixels_alpha_lt_250", "pixels_noirs_alpha_lt_250",
                                   "a_pixels_bord_dans_bloc_ecarte", "b_pixels_noirs_interieurs",
                                   "c_pixels_coin_diagonale_sans_cote_vide"), 0))
    hashes = {wed_path.name: sha256_bytes(wed_data), tis_path.name: sha256_bytes(tis_data)}
    prefix = base[0] + base[2:]
    for page, page_tiles in sorted(by_page.items()):
        name = f"{prefix}{page:02d}.PVRZ"
        packed = (args.override / name).read_bytes()
        hashes[name] = sha256_bytes(packed)
        _, fmt, width, height, _ = parse_pvr(packed)
        if fmt != 11:
            raise ValueError(f"{name}: BC3 requis")
        image = np.asarray(decode_pvrz_page(packed))
        for x, y, frame, tile_id, tx, ty, neighbors in page_tiles:
            if (tx % PADDED, ty % PADDED) != (PADDING, PADDING) or (
                tx + CORE + PADDING > width or ty + CORE + PADDING > height
            ):
                raise ValueError(f"{name}: padding de 4 px non verifie pour la tuile {tile_id} ({tx},{ty})")
            tile = image[ty - PADDING:ty + CORE + PADDING, tx - PADDING:tx + CORE + PADDING]
            neighbor_list = ",".join(f"{direction}:{kind}" for direction, kind in neighbors.items())
            identity = (x, y, frame, tile_id, name, neighbor_list)
            measure_tile(tile, neighbors, identity, (tx, ty), writer, totals, args.max_lum, args.min_inner_alpha)

    print(json.dumps({"wed": wed_path.stem, "override": str(args.override.resolve()),
                      "cellules_mesurees": len(measured_cells), "bits": args.slot_bits,
                      "max_lum": args.max_lum, "min_alpha_interieur": args.min_inner_alpha,
                      **totals, "sha256": hashes}, indent=2), file=sys.stderr)


if __name__ == "__main__":
    main()
