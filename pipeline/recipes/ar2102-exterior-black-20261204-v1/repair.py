"""Restore native opacity on the black exterior of AR2102, alpha blocks only."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct
import zlib
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))

from build_graphics_inventory import KeyIndex
from build_map_opening import TILE, TIS, PVRZ, page_name
from build_water_route1_batch import parse_pvr, parse_standalone_tis, parse_wed
from mos_decode import decode_pvrz_page
from workspace_paths import resolve_path_reference

ALPHA = {
    255: np.array([255, 255, 0, 0, 0, 0, 0, 0], np.uint8),
    0: np.zeros(8, np.uint8),
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rgb_black(pixels):
    return pixels[:, :, :3].max(axis=2) == 0


def read_art(game, override):
    source = KeyIndex(game)
    stock_raw, _, _ = source.resolve_tileset(source.by_key["AR2102", TIS])
    stock_layout = list(TILE.iter_unpack(stock_raw))
    hd_raw = (override / "AR2102.TIS").read_bytes()
    parse_standalone_tis(hd_raw)
    hd_offset = struct.unpack_from("<I", hd_raw, 16)[0]
    hd_layout = list(TILE.iter_unpack(hd_raw[hd_offset:]))

    def stock_page(page):
        return source.resolve(source.by_key[page_name("AR2102", page), PVRZ])

    def hd_page(page):
        return (override / (page_name("AR2102", page) + ".PVRZ")).read_bytes()

    def read_tile(layout, dimension, read_page):
        pages = {}
        clear = np.zeros((dimension, dimension, 4), dtype=np.uint8)

        def tile(index):
            page, x, y = layout[index]
            if page < 0:
                return clear
            if page not in pages:
                pages[page] = np.asarray(decode_pvrz_page(read_page(page)).convert("RGBA"))
            return pages[page][y:y + dimension, x:x + dimension]

        return tile

    return read_tile(stock_layout, 64, stock_page), read_tile(hd_layout, 256, hd_page), hd_layout


def void_mask(cells, width, height, cell, opaque, stock):
    x, y = cell["x"], cell["y"]
    result = np.zeros((64, 64), bool)
    if x > 0:
        other = cells[y * width + x - 1]
        if not other["flags"] & 2:
            allow = rgb_black(stock(other["primary"][0]))[:, -2:].all(1) & opaque[:, :2].all(1)
            result[:, :2] |= allow[:, None]
    if x + 1 < width:
        other = cells[y * width + x + 1]
        if not other["flags"] & 2:
            allow = rgb_black(stock(other["primary"][0]))[:, :2].all(1) & opaque[:, -2:].all(1)
            result[:, -2:] |= allow[:, None]
    if y > 0:
        other = cells[(y - 1) * width + x]
        if not other["flags"] & 2:
            allow = rgb_black(stock(other["primary"][0]))[-2:, :].all(0) & opaque[:2, :].all(0)
            result[:2, :] |= allow[None, :]
    if y + 1 < height:
        other = cells[(y + 1) * width + x]
        if not other["flags"] & 2:
            allow = rgb_black(stock(other["primary"][0]))[:2, :].all(0) & opaque[-2:, :].all(0)
            result[-2:, :] |= allow[None, :]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game", default="config://bg2ee_game_root")
    parser.add_argument("--source", type=Path, help="Dossier contenant les pages HD sources, le WED et le TIS")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    game = resolve_path_reference(args.game, required=True).resolve()
    output = args.output.resolve()
    if not output.is_relative_to(ROOT) or output.is_relative_to(game):
        raise ValueError("Choisir une sortie dans le dépôt et hors du jeu.")
    tiles = args.source.resolve() if args.source else game / "override"
    wed = parse_wed((tiles / "AR2102.WED").read_bytes())
    cells = wed["cells"]
    width, height = (wed["layers"][0][key] for key in ("width", "height"))
    stock, hd, records = read_art(game, tiles)
    uses = Counter(i for cell in cells for i in [*cell["primary"], cell["secondary"]])
    physical = Counter(record for record in records if record[0] >= 0)
    edits = defaultdict(list)
    targets = []
    for cell in cells:
        second = cell["secondary"]
        if cell["count"] != 1 or not cell["flags"] & 2 or second == 65535:
            continue
        first = cell["primary"][0]
        primary_stock, secondary_stock = stock(first), stock(second)
        matte = rgb_black(primary_stock) & (primary_stock[:, :, 3] == 255) & (secondary_stock[:, :, 3] == 0)
        border = void_mask(cells, width, height, cell, matte, stock)
        if not border.any():
            continue
        hi = np.repeat(np.repeat(border, 4, axis=0), 4, axis=1)
        primary, secondary = hd(first), hd(second)
        hi &= rgb_black(primary) & rgb_black(secondary)
        if not (hi & ((primary[:, :, 3] != 255) | (secondary[:, :, 3] != 0))).any():
            continue
        padding = np.pad(hi, 4, mode="edge")
        blocks = padding.reshape(66, 4, 66, 4).all(axis=(1, 3))
        if not blocks.any():
            continue
        targets.append({"cell": [cell["x"], cell["y"]], "tiles": [first, second],
                        "void_blocks": int(blocks.sum())})
        for tile, alpha in ((first, 255), (second, 0)):
            page, x, y = records[tile]
            assert page >= 0 and x >= 4 and y >= 4 and x % 4 == 0 and y % 4 == 0
            assert physical[records[tile]] == 1 and uses[tile] == 1, (tile, records[tile])
            edits[page].append((tile, x, y, blocks, alpha))

    expected_pages = set(range(9, 16))
    if len(targets) != 26 or set(edits) != expected_pages:
        raise ValueError(f"Empreinte spatiale AR2102 divergente : {len(targets)} tuiles, pages {sorted(edits)}")
    protected_names = ["AR2102.WED", "AR2102.TIS", "YFAPVO.TIS", "YFAPVOR.TIS", "YAPVO00.PVRZ", "YAPVOR00.PVRZ"]
    protected_names += [f"A2102{page:02d}.PVRZ" for page in range(9)]
    preserved = {name: sha((tiles / name).read_bytes()) for name in protected_names}
    output.mkdir()
    files = {}
    for page, page_edits in sorted(edits.items()):
        name = f"A2102{page:02d}.PVRZ"
        original = (tiles / name).read_bytes()
        raw, fmt, w, h, start = parse_pvr(original)
        assert fmt == 11
        dxt = np.frombuffer(raw, np.uint8, offset=start).reshape(h // 4, w // 4, 16)
        before = dxt.copy()
        covered = np.zeros(dxt.shape[:2], bool)
        for tile, x, y, mask, alpha in page_edits:
            bx, by = (x - 4) // 4, (y - 4) // 4
            coverage = covered[by:by+66, bx:bx+66]
            assert not (coverage & mask).any(), tile
            coverage |= mask
            dxt[by:by+66, bx:bx+66, :8][mask] = ALPHA[alpha]
        assert np.array_equal(before[~covered], dxt[~covered])
        assert np.array_equal(before[:, :, 8:], dxt[:, :, 8:])
        changed = np.any(before != dxt, axis=2)
        if not changed.any():
            continue
        data = struct.pack("<I", len(raw)) + zlib.compress(raw, 6)
        assert zlib.decompress(data[4:]) == raw
        (output / name).write_bytes(data)
        files[name] = {"before": sha(original), "after": sha(data), "bc3_alpha_blocks": int(changed.sum())}
        assert np.array_equal(np.asarray(decode_pvrz_page(original))[:,:,:3],
                              np.asarray(decode_pvrz_page(data))[:,:,:3])
    if set(files) != {f"A2102{page:02d}.PVRZ" for page in expected_pages}:
        raise ValueError("Jeu de pages corrigées divergent")
    if sum(row["bc3_alpha_blocks"] for row in files.values()) != 13466:
        raise ValueError("Nombre de blocs alpha BC3 divergent")
    (output / "repair.json").write_text(json.dumps({"wed": "AR2102", "files": files, "preserved": preserved, "targets": targets,
        "changes": "alpha BC3 primaire opaque et secondaire transparent sur le vide noir natif, bordure de tuile et marge"},
        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(len(targets), "paires de bordure", len(files), "pages",
          sum(row["bc3_alpha_blocks"] for row in files.values()), "blocs alpha BC3")


if __name__ == "__main__":
    main()
