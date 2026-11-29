"""Patch the installed AR1300 ground tiles and extract both real decoder endpoints."""
from collections import Counter, defaultdict
import hashlib
from io import BytesIO
import json
from pathlib import Path
import struct
import sys
import zlib

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from build_water_route1_batch import parse_pvr, parse_standalone_tis, parse_wed
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

RUN = Path(__file__).resolve().parent
ORIGIN = (11392, 7936)
SIZE = 2048
GAME = get_path("bg2ee_game_root", required=True)
LIVE = GAME / "override"
REF = ROOT / ".tmp/ar1300-open-cleanup-20261128/AR1300-open-x4-reference.png"
CLEAN = RUN.parent / "ar1300-open-bridge-cleanup-20261128-v1/AR1300-pont-levis-ouvert-nettoye-x4.png"


def digest(data):
    return hashlib.sha256(data).hexdigest().upper()


def main():
    out = RUN / "map-patch"
    if out.exists():
        raise FileExistsError(out)
    tis_bytes = (LIVE / "AR1300.TIS").read_bytes()
    wed_bytes = (LIVE / "AR1300.WED").read_bytes()
    tis = parse_standalone_tis(tis_bytes)["entries"]
    parsed = parse_wed(wed_bytes)
    assert (parsed["layers"][0]["width"], parsed["layers"][0]["height"]) == (80, 60)
    _, count, _, _, door_table, tile_table = struct.unpack_from("<6I", wed_bytes, 8)
    door = next(door_table + index * 26 for index in range(count)
                if wed_bytes[door_table + index * 26:door_table + index * 26 + 8] == b"BRIDGE01")
    start, count = struct.unpack_from("<HH", wed_bytes, door + 10)
    bridge = set(struct.unpack_from(f"<{count}H", wed_bytes, tile_table + 2 * start))
    assert len(bridge) == 34
    referenced = Counter(tile for cell in parsed["cells"] for tile in cell["primary"])
    referenced.update(cell["secondary"] for cell in parsed["cells"] if cell["secondary"] != 65535)
    physical = Counter(tis)
    by_page = defaultdict(list)
    memo = {}

    def page(number):
        if number not in memo:
            name = f"A1300{number:02}.PVRZ"
            packed = (LIVE / name).read_bytes()
            raw, fmt, width, height, offset = parse_pvr(packed)
            memo[number] = (name, packed, raw, fmt, width, height, offset, decode_pvrz_page(packed))
        return memo[number]

    clean = np.asarray(Image.open(CLEAN).convert("RGB"))
    original = np.asarray(Image.open(REF).convert("RGB"))
    delta = np.any(clean != original, axis=-1)
    opened = Image.new("RGB", (SIZE, SIZE))
    closed = Image.new("RGB", (SIZE, SIZE))
    for index, cell in enumerate(parsed["cells"]):
        local_x = cell["x"] * 256 - ORIGIN[0]
        local_y = cell["y"] * 256 - ORIGIN[1]
        if local_x >= SIZE or local_y >= SIZE or local_x + 256 <= 0 or local_y + 256 <= 0:
            continue
        primary, = cell["primary"]
        alternate = cell["secondary"] if index in bridge and cell["secondary"] != 65535 else primary
        span = (max(0, -local_x), max(0, -local_y),
                min(256, SIZE - local_x), min(256, SIZE - local_y))
        left, top, right, bottom = span
        rect = (local_x + left, local_y + top, local_x + right, local_y + bottom)
        box = np.s_[rect[1]:rect[3], rect[0]:rect[2]]
        for tile, image in ((primary, opened), (alternate, closed)):
            number, x, y = tis[tile]
            assert number != 0xFFFFFFFF
            original_tile = page(number)[7]
            image.paste(original_tile.crop((x + left, y + top, x + right, y + bottom)).convert("RGB"), rect[:2])
        if delta[box].any():
            assert index in bridge and alternate != primary and referenced[primary] == physical[tis[primary]] == 1
            number, x, y = tis[primary]
            assert (x % 264, y % 264) == (4, 4)
            rgb = np.asarray(page(number)[7].crop((x, y, x + 256, y + 256)).convert("RGB")).copy()
            changed = np.zeros((256, 256), bool)
            changed[top:bottom, left:right] = delta[box]
            rgb[top:bottom, left:right][delta[box]] = clean[box][delta[box]]
            by_page[number].append((primary, x, y, changed, rgb, span, rect))

    out.mkdir()
    manifest = {}
    for number, tasks in by_page.items():
        name, before, raw, fmt, width, height, offset, _ = page(number)
        assert fmt == 7
        blocks = np.frombuffer(raw, np.uint8, offset=offset).reshape(height // 4, width // 4, 8)
        original_blocks = blocks.copy()
        allowed = np.zeros(blocks.shape[:2], bool)
        for _, x, y, changed, rgb, _, _ in tasks:
            padded = np.pad(rgb, ((4, 4), (4, 4), (0, 0)), mode="edge")
            dds = BytesIO()
            Image.fromarray(padded).save(dds, format="DDS", pixel_format="DXT1")
            encoded = dds.getvalue()
            assert encoded[84:88] == b"DXT1" and len(encoded) == 128 + 66 * 66 * 8
            rgb_blocks = np.frombuffer(encoded, np.uint8, offset=128).reshape(66, 66, 8)
            mask = np.pad(changed, 4, mode="edge").reshape(66, 4, 66, 4).any((1, 3))
            bx, by = (x - 4) // 4, (y - 4) // 4
            footprint = np.s_[by:by + 66, bx:bx + 66]
            assert not np.any(allowed[footprint] & mask)
            blocks[footprint][mask] = rgb_blocks[mask]
            allowed[footprint] |= mask
        assert np.array_equal(blocks[~allowed], original_blocks[~allowed])
        payload = struct.pack("<I", len(raw)) + zlib.compress(raw, 9)
        output = out / name
        output.write_bytes(payload)
        assert parse_pvr(output.read_bytes())[0] == raw
        decoded = decode_pvrz_page(payload)
        for _, x, y, _, _, span, rect in tasks:
            left, top, right, bottom = span
            opened.paste(decoded.crop((x + left, y + top, x + right, y + bottom)).convert("RGB"), rect[:2])
        manifest[name] = {"before": digest(before), "after": digest(payload), "bytes": len(payload),
                          "tiles": [tile for tile, *_ in tasks],
                          "changed_blocks": int(np.any(blocks != original_blocks, axis=-1).sum())}
    opened.save(RUN / "map-open.png")
    closed.save(RUN / "map-closed.png")
    report = {"area": "AR1300", "origin_x4": list(ORIGIN), "size": SIZE,
              "TIS": digest(tis_bytes), "WED": digest(wed_bytes), "pages": manifest}
    (RUN / "map-patch.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
