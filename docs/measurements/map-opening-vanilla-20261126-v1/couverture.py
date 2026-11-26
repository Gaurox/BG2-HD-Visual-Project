"""Screen installed canonical ARxxxx[N] 4x tilesets for the two-bank WED prototype."""

from collections import defaultdict
from functools import lru_cache
import json
from pathlib import Path
import re
import struct

from terrain import base_cells, bg2lib


@lru_cache(maxsize=None)
def tables(path):
    with path.open("rb") as stream:
        header = stream.read(20)
        assert header[:4] == b"BIFF", path
        files, sets, offset = struct.unpack_from("<III", header, 8)
        stream.seek(offset)
        resources = {loc & 0x3fff: (offset, size) for loc, offset, size, _, _ in
                     struct.iter_unpack("<IIIHH", stream.read(files*16))}
        tilesets = {(loc >> 14) & 63: (count, stride) for loc, _, count, stride, _, _ in
                    struct.iter_unpack("<IIIIHH", stream.read(sets*20))}
        return resources, tilesets


def check(name, hd_header, keys, bifs, game):
    if (name, 1001) not in keys or (name, 1003) not in keys:
        return "no_stock_wed_or_tis"
    loc = keys[name, 1001]
    bif = game / bifs[loc >> 20]
    offset, size = tables(bif)[0][loc & 0x3fff]
    with bif.open("rb") as stream:
        stream.seek(offset)
        wed = stream.read(size)
    active_file = game / "override" / (name + ".WED")
    effective = active_file.read_bytes() if active_file.exists() else wed
    n_layers, _, overlays = struct.unpack_from("<III", effective, 8)
    for source in (wed, effective):
        start = struct.unpack_from("<I", source, 16)[0] + 4
        if source[start:start+8].rstrip(b"\0").decode().upper() != name:
            return "base_selects_other_tis"
    stock_cells = base_cells(wed)
    active_cells = stock_cells if effective == wed else base_cells(effective)
    if stock_cells != active_cells:
        return "base_cells_changed"
    _, _, cells = active_cells
    loc = keys[name, 1003]
    count, stride = tables(game / bifs[loc >> 20])[1][(loc >> 14) & 63]
    hd_count, hd_stride, _, _ = struct.unpack_from("<4I", hd_header, 8)
    if stride != 12 or hd_stride != 12 or max(i for ids, alt, *_ in cells for i in (*ids, alt)) >= min(count, hd_count):
        return "indices_or_format_incompatible"
    flags = 0
    for cell in cells:
        flags |= cell[2]
    for slot in range(1, min(5, n_layers)):
        w, h, ref = struct.unpack_from("<HH8s", effective, overlays+24*slot)
        if w == h == 0 and not ref.strip(b"\0 ") and not flags & (1 << slot):
            return "structural_candidate"
    return "no_empty_declared_slot"


if __name__ == "__main__":
    game = Path(bg2lib.GAME_DIR)
    bifs, entries = bg2lib.load_key()
    keys = {(n.upper(), kind): loc for n, kind, loc in entries}
    groups = defaultdict(list)
    for tis in sorted((game/"override").glob("*.TIS")):
        if not re.fullmatch("AR[0-9]{4}N?", tis.stem, re.I):
            continue
        with tis.open("rb") as stream:
            head = stream.read(24)
        if head[:8] == b"TIS V1  " and struct.unpack_from("<I", head, 20)[0] == 256:
            groups[check(tis.stem.upper(), head, keys, bifs, game)].append(tis.stem.upper())
    print(json.dumps({"counts": {k: len(v) for k, v in groups.items()},
                      "groups": {k: " ".join(v) for k, v in groups.items()}}, indent=2))
