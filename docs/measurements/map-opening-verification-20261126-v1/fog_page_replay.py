"""Replay saved exploration against base WED/TIS page references and first M tile diagnostics."""

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import struct
import sys
import zlib

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from bg2lib import load_key, resolve_resource
from workspace_paths import get_path


def read_saved_area(save, area):
    assert save[:8] == b"SAV V1.0"
    pos = 8
    while pos < len(save):
        size = struct.unpack_from("<I", save, pos)[0]
        name = save[pos + 4:pos + 4 + size].rstrip(b"\0").decode("ascii")
        pos += 4 + size
        raw_size, packed = struct.unpack_from("<II", save, pos)
        pos += 8
        if name.upper() == area + ".ARE":
            raw = zlib.decompress(save[pos:pos + packed])
            assert len(raw) == raw_size and raw[:8] == b"AREAV1.0"
            return raw
        pos += packed
    raise ValueError("Area absent from this save")


def read_base_cells(wed, tis, area):
    assert wed[:8] == b"WED V1.3" and tis[:8] == b"TIS V1  "
    overlay = struct.unpack_from("<I", wed, 16)[0]
    w, h, name, _, _, tilemap, lookup = struct.unpack_from("<HH8sHHII", wed, overlay)
    assert name.rstrip(b"\0").decode() == area
    n_tiles, record_size, offset, side = struct.unpack_from("<4I", tis, 8)
    assert record_size == 12 and side == 256
    cells = []
    for cell in range(w * h):
        start, count, alt = struct.unpack_from("<HHh", wed, tilemap + 10 * cell)
        tiles = list(struct.unpack_from(f"<{count}H", wed, lookup + 2 * start))
        if alt >= 0:
            tiles.append(alt)
        assert all(0 <= t < n_tiles for t in tiles)
        pages = {struct.unpack_from("<i", tis, offset + 12 * t)[0] for t in tiles}
        cells.append({area[0] + area[2:] + f"{p:02d}" for p in pages if p >= 0})
    return w, h, cells


def trace_pages(log, events, area):
    start, stop = [dt.datetime.fromisoformat(e["wall"]).replace(tzinfo=None) for e in events[:2]]
    assert [e["label"] for e in events[:2]] == ["zone1", "zone-close"]
    pattern = re.compile(rf"\bpvr=({re.escape(area[0] + area[2:])}\d+)\s")
    pages = set()
    for line in log.splitlines():
        if "TILE_PAGE_DIAG" in line and start <= dt.datetime.fromisoformat(line[1:24]) < stop:
            m = pattern.search(line)
            if m:
                pages.add(m[1])
    assert pages
    return pages


def negative_control(save_dir):
    area = read_saved_area((save_dir / "000000034-gouvernement/BALDUR.SAV").read_bytes(), "AR1000")
    size, offset = struct.unpack_from("<II", area, 0x9c)
    mask = area[offset:offset+size]
    points = 161 * 121  # AR1000 has the same 80 x 60 WED dimensions.
    bits = np.unpackbits(np.frombuffer(mask, dtype=np.uint8), bitorder="little")
    assert len(mask) == (points + 7) // 8 and bits[:points].all() and not bits[points:].any()
    return dict(area="AR1000", save="000000034-gouvernement", area_sha256=hashlib.sha256(area).hexdigest(),
                explored_count=int(bits.sum()), fog_points=points, base_pages_skippable_by_unexplored_fog=0)


def compare_reference_screenshot(image_path, retained):
    # Two clear scanlines on the settled AR0700 reference, orthogonal to the area bounds.
    im = np.asarray(Image.open(image_path).convert("RGB"), dtype=np.int16)
    assert im.shape == (642, 1200, 3)
    uniform = (im == (3, 1, 3)).all(axis=2)
    x0, x1 = np.flatnonzero(uniform[400])[[0, -1]].tolist()
    y0, y1 = np.flatnonzero(uniform[:, 950])[[0, -1]].tolist()
    raster = im[y0:y1+1, x0:x1+1]
    nonuniform = ~uniform[y0:y1+1, x0:x1+1]
    yy, xx = np.indices(nonuniform.shape)
    tile_x = xx * retained.shape[1] // nonuniform.shape[1]
    tile_y = yy * retained.shape[0] // nonuniform.shape[0]
    outside = nonuniform & ~retained[tile_y, tile_x]
    # Independently locate horizontal/vertical green viewport lines and allow their filtered edges.
    r, g, b = raster.transpose(2, 0, 1)
    green = (g > r * 2 + 20) & (g > b * 2 + 20)
    gx = np.flatnonzero(green.sum(axis=0) > 50)
    gy = np.flatnonzero(green.sum(axis=1) > 50)
    left, right, top, bottom = int(gx.min()), int(gx.max()), int(gy.min()), int(gy.max())
    border = (((abs(xx-left) <= 3) | (abs(xx-right) <= 3)) & (yy >= top-3) & (yy <= bottom+3)) | (
        ((abs(yy-top) <= 3) | (abs(yy-bottom) <= 3)) & (xx >= left-3) & (xx <= right+3))
    return dict(image_sha256=hashlib.sha256(image_path.read_bytes()).hexdigest(),
                fog_rgb=[3,1,3], map_rectangle_inclusive=[x0,y0,x1,y1],
                green_viewport_rectangle_inclusive=[x0+left,y0+top,x0+right,y0+bottom],
                nonuniform_inside_map=int(nonuniform.sum()), outside_envelope=int(outside.sum()),
                outside_envelope_away_from_viewport_lines=int((outside & ~border).sum()))


def replay(save_dir, capture_dir, trial):
    meta = json.loads((capture_dir / (trial + "-meta.json")).read_text())
    area = meta["area"]
    sav = (save_dir / meta["save"] / "BALDUR.SAV").read_bytes()
    are = read_saved_area(sav, area)
    assert are[8:16].rstrip(b"\0").decode() == area
    override = get_path("bg2ee_game_root") / "override"
    tis = (override / (area + ".TIS")).read_bytes()
    wed_path = override / (area + ".WED")
    if wed_path.exists():
        wed, wed_source = wed_path.read_bytes(), "override"
    else:
        bifs, resources = load_key()
        locator, = [loc for name, kind, loc in resources if name.upper() == area and kind == 0x3e9]
        wed, wed_source = resolve_resource(bifs, locator)
    width, height, cells = read_base_cells(wed, tis, area)
    size, offset = struct.unpack_from("<II", are, 0x9c)
    w, h = 2 * width + 1, 2 * height + 1
    assert size == (w * h + 7) // 8 and offset + size <= len(are)
    saved_mask = np.unpackbits(np.frombuffer(are[offset:offset+size], dtype=np.uint8), bitorder="little")
    assert not saved_mask[w*h:].any()
    explored = saved_mask[:w*h].reshape(h, w)
    events_buf = (capture_dir / (trial + "-zone") / "events.json").read_bytes()
    log = (capture_dir / (trial + "-renderer.log")).read_bytes()
    observed = trace_pages(log.decode("utf-8"), json.loads(events_buf)["events"], area)
    all_pages = set.union(*cells)
    assert observed <= all_pages
    rows = []
    visual = None
    for margin in (0, 1, 2, 4):
        preserved = set()
        retained = np.zeros((height,width), dtype=bool)
        for k, pages in enumerate(cells):
            x, y = 2 * (k % width), 2 * (k // width)
            # Nine fog samples including the tile's far edges. Dilate by whole WED tiles.
            ring = 2 * margin
            if explored[max(0, y-ring):min(h, y+3+ring), max(0, x-ring):min(w, x+3+ring)].any():
                retained[k // width, k % width] = True
                preserved.update(pages)
        hidden = sorted(observed - preserved)
        if trial == "p_orig_on1" and margin == 1:
            visual = compare_reference_screenshot(capture_dir / (trial + "-map1.png"), retained)
        rows.append(dict(extra_margin_wed_tiles=margin, retained_wed_cells=int(retained.sum()),
                         retained_base_pages=len(preserved), observed_exclusively_outside=len(hidden),
                         ids_exclusively_outside=hidden))
    return dict(trial=trial, area=area, save=meta["save"], wed_source=wed_source, file_hashes={
        key:hashlib.sha256(value).hexdigest() for key,value in
        [("BALDUR.SAV",sav),(area+".ARE",are),(area+".WED",wed),(area+".TIS",tis),
         ("renderer.log",log),("events.json",events_buf)]},
        world_tiles=[width,height], saved_fog_grid=[w,h], explored_count=int(explored.sum()),
        fog_points=explored.size, base_wed_pages=len(all_pages), new_base_page_ids_logged=len(observed),
        replay=rows, visual_check_one_tile_margin=visual, fully_explored_control=negative_control(save_dir))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    lab = ROOT / ".tmp/map-opening-tests-20261126-v1"
    parser.add_argument("--saves", type=Path, default=lab / "profile/save")
    parser.add_argument("--captures", type=Path, default=lab / "captures")
    parser.add_argument("--trial", default="p_orig_on1")
    args = parser.parse_args()
    print(json.dumps(replay(args.saves, args.captures, args.trial), indent=2))
