"""Build the private AR1000 data and run a real-click return experiment."""

import argparse
import re
import shutil
import struct
import time

import return_worker as worker


bench = worker.bench
lab = bench.ROOT.parent / "map-opening-dynamic-20261126-v1"
plan = lab / "private-cache"
bindings = lab / "return-target.bindings"
adaptive_bindings = lab / "return-target-adaptive.bindings"
dll = lab / "build/Release/InfinityEngine-Enhancer.dll"


def build_data():
    plan.mkdir(parents=True, exist_ok=True)
    records = {}
    for direction in ("south", "north"):
        index, _ = worker.make_index(direction, ordered=True)
        header = (index / "pages.index").read_text(encoding="ascii").splitlines()
        for line in header[3:]:
            name = line.split()[1]
            if name not in records:
                records[name] = line
                shutil.copyfile(index / f"{name}.b1pvrz", plan / f"{name}.b1pvrz")
    assert 0 < len(records) <= 64
    (plan / "pages.index").write_text("\n".join(["IEE_PRIVATE_PVRZ_RETURN_V1", *header[1:3], *records.values()]) + "\n", encoding="ascii")
    tis = (bench.INSTALL / "override/AR1000.TIS").read_bytes()
    tiles = [page for page, _, _ in struct.iter_unpack("<iii", tis[24:])]
    page_masks = [0] * (max(tiles) + 1)
    binding_lines = ["IEE_PRELOAD_BINDINGS_V2 AR1000"]
    for bit, name in enumerate(records):
        page = int(name[5:])
        page_masks[page] = 1 << bit
        binding_lines.append(f"PAGE {name} AR1000 {page} {tiles.index(page)}")
    bindings.write_text("\n".join(binding_lines) + "\n", encoding="ascii")
    shutil.copyfile(bindings, adaptive_bindings)
    wed = (bench.ROOT / "banks/AR1000/AR1000.WED").read_bytes()
    width, height, _, _, _, tilemap, lookup = struct.unpack_from("<HH8sHHII", wed, struct.unpack_from("<I", wed, 16)[0])
    assert (width, height) == (80, 60)
    cells = []
    for i in range(width * height):
        first, count, alternate = struct.unpack_from("<HHh", wed, tilemap + 10 * i)
        indices = struct.unpack_from(f"<{count}H", wed, lookup + 2 * first)
        mask = 0
        for index in (*indices, alternate):
            if index >= 0 and tiles[index] >= 0:
                mask |= page_masks[tiles[index]]
        cells.append(mask)
    out = lab / "source/src/iee/return_trial_data.h"
    with out.open("w", encoding="ascii") as stream:
        stream.write("#pragma once\n#include <array>\n#include <cstdint>\nnamespace iee::return_trial {\n")
        for name, items in (("cells", cells), ("pageMasks", page_masks)):
            stream.write(f"inline constexpr std::array<std::uint64_t, {len(items)}> {name}{{\n")
            for start in range(0, len(items), 8):
                stream.write("    " + ", ".join(f"0x{value:X}ull" for value in items[start:start+8]) + ",\n")
            stream.write("};\n")
        stream.write("}\n")
    print(f"Private trial data: {len(records)} pages, {len(cells)} cells", flush=True)


def configure(args):
    assert bench.sha(bench.CLONE / "EEex.dll") == "adc09b72951a28fed7b56ca1eba530f54c90505a495432f97401ea3c9b19a4c9"
    identity = worker.prior.prepare(args)
    ini = bench.CLONE / "InfinityEngine-Enhancer.ini"
    content = ini.read_text(encoding="utf-8-sig")
    keys = {"EnableMapPagePrepare": args.dynamic, "EnableMapPagePreload": args.dynamic,
            "MapPagePreloadBindings": (adaptive_bindings if args.mode == "adaptive" else bindings).as_posix(),
            "MapPagePrepareCache": plan.as_posix()}
    for key, value in keys.items():
        if isinstance(value, bool):
            value = str(value).lower()
        content, n = re.subn(rf"(?m)^{key}\s*=.*$", lambda _: f"{key} = {value}", content)
        assert n == 1, key
    content = content.replace("[Rendering]\n", "[Rendering]\nEnableMapPagePrepareFastInflate = true\nEnableAr1000MapPreload30Fps = true\n", 1)
    if args.phases:
        content = content.replace("[Rendering]\n", "[Rendering]\nEnableMapPvrPhaseDiagnostics = true\n", 1)
    worker.replace_private(ini, content.encode("utf-8"))
    worker.replace_private(bench.CLONE / "InfinityEngine-Enhancer.dll", dll.read_bytes())
    if args.dynamic:
        script = bench.CLONE / "EEex_scripts/EEex_UncapFPS.lua"
        code = script.read_bytes()
        start = b"local auditContinueDuringReturn=true"
        assert code.count(start) == 1
        script.write_bytes(code.split(start)[0])
    return dict(identity, dll_sha256=bench.sha(bench.CLONE / "InfinityEngine-Enhancer.dll"), ini_sha256=bench.sha(ini))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", action="store_true")
    parser.add_argument("--double-click", action="store_true")
    parser.add_argument("--phases", action="store_true")
    parser.add_argument("label", nargs="?")
    parser.add_argument("mode", nargs="?", choices=("native", "dynamic", "adaptive"))
    args = parser.parse_args()
    if args.data:
        build_data()
        raise SystemExit(0)
    if not args.label or not args.mode:
        parser.error("a label and mode are required")
    args.dynamic = args.mode != "native"
    args.variant = "budget"
    args.area, args.renderer, args.zoom = "AR1000", "dual", "on"
    args.pan = True
    args.stable_files = False
    args.notes = args.marker = None
    args.fps_limit = 30
    args.logical_cpus = worker.prior.efficiency_cores()
    args.affinity_from_save_menu = True
    original_choose_save = bench.choose_save

    def choose_save(folder):
        window = bench.game()
        pid = bench.win32process.GetWindowThreadProcessId(window)[1]
        process = bench.psutil.Process(pid)
        assert set(args.logical_cpus) <= set(process.cpu_affinity())
        process.cpu_affinity(args.logical_cpus)
        assert process.cpu_affinity() == args.logical_cpus
        print(f"Private game limited to logical CPUs {args.logical_cpus}", flush=True)
        original_choose_save(folder)

    bench.choose_save = choose_save
    if args.double_click:
        class Capture(bench.ui.Capture):
            def mark(self, label, action):
                if label == "recenter":
                    first = (769, 367) if "north" in args.label else (457, 148)
                    super().mark("recenter-first", lambda: bench.ui.click(*first))
                    time.sleep(.28)
                super().mark(label, action)

        bench.ui.Capture = Capture
    bench.prepare = configure
    original = {p: p.read_bytes() for p in (bench.CLONE / "InfinityEngine-Enhancer.ini", bench.CLONE / "InfinityEngine-Enhancer.dll")}
    try:
        bench.run(args)
    finally:
        for path, data in original.items():
            if path.read_bytes() != data:
                worker.replace_private(path, data)
