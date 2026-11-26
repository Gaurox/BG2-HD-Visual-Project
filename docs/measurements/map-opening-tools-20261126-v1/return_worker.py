"""Isolate the renderer's existing CPU preparation on the 30 FPS return path."""

import argparse
from datetime import datetime
import json
from math import floor
import re
import struct
import zlib

import return_30fps as prior


bench = prior.bench
EXPERIMENT = bench.ROOT / "worker-return-20261126-v1"
DLL = bench.ROOT.parent / "ar1000-cpu-deferred-20261124-v2/cpu-deferred-runtime.dll"
PATTERN = re.compile(r"\bpvr=(A1000\d+)\s")


def load_order(wed, offset, needed, viewport):
    tis = (bench.INSTALL / "override/AR1000.TIS").read_bytes()
    tiles = [page for page, _, _ in struct.iter_unpack("<iii", tis[24:])]
    width, height, _, _, _, tilemap, lookup = struct.unpack_from("<HH8sHHII", wed, offset)
    x, y, half_width, half_height = map(float, viewport.split())
    seen = {}
    for row in range(max(0, floor((y - half_height) / 64) - 1), min(height - 1, floor((y + half_height) / 64) + 1) + 1):
        for col in range(max(0, floor((x - half_width) / 64) - 1), min(width - 1, floor((x + half_width) / 64) + 1) + 1):
            first, count, alternate = struct.unpack_from("<HHh", wed, tilemap + 10 * (row * width + col))
            indices = struct.unpack_from(f"<{count}H", wed, lookup + 2 * first)
            for page in sorted({tiles[i] for i in (*indices, alternate) if i >= 0} - {-1}):
                seen.setdefault(f"A1000{page:02}", None)
    names = [name for name in reversed(seen) if name in needed]
    assert set(names) == set(needed)
    return names


def make_index(destination, ordered):
    label = f"pre_close_30e_budget_{destination}_20261126_104645"
    events_path = bench.CAPTURES / f"{label}-zone/events.json"
    events = {e["label"]: datetime.fromisoformat(e["wall"]).replace(tzinfo=None)
              for e in json.loads(events_path.read_text())["events"]}
    log = bench.CAPTURES / f"{label}-renderer.log"
    pages = list(dict.fromkeys(match[1] for line in log.read_text(encoding="utf-8-sig").splitlines()
                               if "TILE_PAGE_DIAG" in line and (match := PATTERN.search(line))
                               and events["zone-close"] <= datetime.fromisoformat(line[1:24]) < events["zone2"]))
    assert 0 < len(pages) <= 32
    target = EXPERIMENT / (destination + ("-ordered" if ordered else ""))
    target.mkdir(parents=True, exist_ok=True)
    wed = (bench.ROOT / "banks/AR1000/AR1000.WED").read_bytes()
    count = struct.unpack_from("<I", wed, 8)[0]
    pos = struct.unpack_from("<I", wed, 16)[0]
    if ordered:
        viewport = json.loads((bench.CAPTURES / f"{label}-preload.json").read_text())["Selected"]
        pages = load_order(wed, pos, pages, viewport)
    overlays = []
    for i in range(count):
        w, h, raw = struct.unpack_from("<HH8s", wed, pos + 24 * i)
        overlays.append(raw.rstrip(b"\0").decode("ascii") if w and h else "-")
    index = ["IEE_PRIVATE_PVRZ_V2", f"AREA AR1000 {count}", "OVERLAYS " + " ".join(overlays)]
    for name in pages:
        data = (bench.INSTALL / "override" / f"{name}.PVRZ").read_bytes()
        decoded, = struct.unpack_from("<I", data)
        assert len(zlib.decompress(data[4:])) == decoded
        path = target / f"{name}.b1pvrz"
        if not path.exists():
            path.write_bytes(data)
        assert path.read_bytes() == data
        index.append(f"PAGE {name} {len(data)} {decoded} {zlib.crc32(data[4:])}")
    (target / "pages.index").write_text("\n".join(index) + "\n", encoding="ascii")
    return target, len(pages)


def replace_private(path, data):
    assert path.parent == bench.CLONE
    temp = path.with_suffix(".return-worker-tmp")
    with temp.open("xb") as stream:
        stream.write(data)
    temp.replace(path)


def configure(args, index):
    identity = prior.prepare(args)
    ini = bench.CLONE / "InfinityEngine-Enhancer.ini"
    values = {"EnableMapPagePrepare": "true" if args.worker else "false",
              "EnableMapPagePreload": "false", "MapPagePrepareCache": index.as_posix()}
    content = ini.read_text(encoding="utf-8-sig")
    for key, value in values.items():
        content, n = re.subn(rf"(?m)^{key}\s*=.*$", lambda _: f"{key} = {value}", content)
        assert n == 1, key
    content = content.replace("[Rendering]\n", "[Rendering]\nEnableMapPagePrepareFastInflate = true\n", 1)
    replace_private(ini, content.encode("utf-8"))
    replace_private(bench.CLONE / "InfinityEngine-Enhancer.dll", DLL.read_bytes())
    identity.update(dll_sha256=bench.sha(bench.CLONE / "InfinityEngine-Enhancer.dll"), ini_sha256=bench.sha(ini))
    return identity


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label")
    parser.add_argument("mode", choices=("native", "prepared", "ordered"))
    args = parser.parse_args()
    args.worker = args.mode != "native"
    args.variant = "budget"
    args.area, args.renderer, args.zoom = "AR1000", "dual", "on"
    args.pan = True
    args.stable_files = False
    args.notes = args.marker = None
    args.fps_limit = 30
    args.logical_cpus = prior.efficiency_cores()
    index, args.plan_pages = make_index("north" if "north" in args.label else "south", args.mode == "ordered")
    prior.configure_affinity(args.logical_cpus)
    bench.prepare = lambda cli: configure(cli, index)
    original = {p: p.read_bytes() for p in (bench.CLONE / "InfinityEngine-Enhancer.ini",
                                            bench.CLONE / "InfinityEngine-Enhancer.dll")}
    try:
        bench.run(args)
    finally:
        for path, data in original.items():
            if path.read_bytes() != data:
                replace_private(path, data)
