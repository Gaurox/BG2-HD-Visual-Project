"""Compare the effective WED base layer, installed HD TIS and stock KEY/BIF terrain."""

from collections import Counter
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "pipeline/scripts"))
import bg2lib


def digest(data):
    return hashlib.sha256(data).hexdigest()


def base_cells(wed):
    assert wed[:8] == b"WED V1.3"
    offset = struct.unpack_from("<I", wed, 16)[0]
    width, height, _, _, _, tilemap, lookup = struct.unpack_from("<HH8sHHII", wed, offset)
    cells = []
    for cell in range(width * height):
        start, count, alt, flags, rate, extra = struct.unpack_from("<HHhBBH", wed, tilemap + 10 * cell)
        indices = struct.unpack_from(f"<{count}H", wed, lookup + 2 * start)
        cells.append((indices, alt, flags, rate, extra))
    return width, height, cells


def inventory(area, bifs, keys, override):
    stock_wed, _ = bg2lib.resolve_resource(bifs, keys[area, 1001])
    active_wed_path = override / (area + ".WED")
    active_wed = active_wed_path.read_bytes() if active_wed_path.exists() else stock_wed
    width, height, cells = base_cells(active_wed)
    sw, sh, original_cells = base_cells(stock_wed)
    assert (sw, sh) == (width, height)
    used = {i for indices, alt, *_ in cells for i in (*indices, alt) if i >= 0}

    stock, count, stride, stock_bif = bg2lib.resolve_tileset_resource(bifs, keys[area, 1003])
    hd_file = (override / (area + ".TIS")).read_bytes()
    hd_count, hd_stride, offset, side = struct.unpack_from("<4I", hd_file, 8)
    assert hd_file[:8] == b"TIS V1  " and hd_stride == stride == 12 and side == 256
    assert max(used) < min(count, hd_count)
    output = dict(cells=width*height, referenced_indices=len(used), source_tis_bif=stock_bif,
                  active_wed_sha256=digest(active_wed), original_wed_sha256=digest(stock_wed),
                  changed_base_cells=sum(a != b for a, b in zip(cells, original_cells)),
                  stock_tis_records_sha256=digest(stock), hd_tis_sha256=digest(hd_file))
    page_sets = []
    for name, table, tile_side in (("stock", stock, 64), ("hd", hd_file[offset:], side)):
        entries = list(struct.iter_unpack("<iii", table))
        pages = sorted({entries[i][0] for i in used if entries[i][0] >= 0})
        page_sets.append(set(pages))
        pvr_sizes = {}
        formats = Counter()
        packed_size = block_size = 0
        for page in pages:
            ref = area[0] + area[2:] + f"{page:02d}"
            if name == "stock":
                packed, _ = bg2lib.resolve_resource(bifs, keys[ref, 0x404])
            else:
                packed = (override / (ref + ".PVRZ")).read_bytes()
            # Only the PVRv3 header is needed to count one block-compressed mip level.
            header = zlib.decompressobj().decompress(packed[4:], 52)
            magic, _, fmt, _, _, h, w, depth, surfaces, faces, mips, meta = struct.unpack("<IIQ9I", header)
            assert magic == 0x03525650 and depth == surfaces == faces == mips == 1
            assert fmt in (7, 9, 11)
            size = ((w + 3) // 4) * ((h + 3) // 4) * (8 if fmt == 7 else 16)
            assert 52 + meta + size == int.from_bytes(packed[:4], "little")
            pvr_sizes[page] = (w, h)
            formats[{7: "BC1", 9: "BC2", 11: "BC3"}[fmt]] += 1
            packed_size += len(packed)
            block_size += size
        for index in used:
            page, x, y = entries[index]
            if page >= 0:
                w, h = pvr_sizes[page]
                assert 0 <= x <= w-tile_side and 0 <= y <= h-tile_side
        output[name] = dict(tis_entries=len(entries), pages=len(pages), formats=formats,
                            pvrz_bytes=packed_size, texture_block_bytes=block_size,
                            solid_tile_entries=sum(entries[i][0] < 0 for i in used))
    output["overlapping_page_names"] = len(page_sets[0] & page_sets[1])
    return output


if __name__ == "__main__":
    bifs, resources = bg2lib.load_key()
    keys = {(name.upper(), kind): locator for name, kind, locator in resources}
    override = Path(bg2lib.GAME_DIR) / "override"
    print(json.dumps({area: inventory(area, bifs, keys, override)
                      for area in ("AR0700", "AR1000", "AR0700N", "AR1000N")}, indent=2))
