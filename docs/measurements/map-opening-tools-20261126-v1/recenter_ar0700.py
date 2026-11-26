"""Run the AR0700 day pilot with a distant click followed by a visible destination."""

import argparse
import struct
import time

from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parents[3] / ".tmp/map-opening-vanilla-20261126-v1"))
import bif_trial as base
import closing_trial as runner


MEASUREMENTS = base.ROOT.parents[1] / "docs/measurements/map-opening-preload-20261126-v1"
AREA = "AR0700"
PREFIX = "A0700"
FIRST_CLICK = (750, 380)
LAST_CLICK = (337, 149)


def probe_code(args):
    tis = (base.INSTALL / "override" / f"{AREA}.TIS").read_bytes()
    pages = [page for page, _, _ in struct.iter_unpack("<iii", tis[24:])]
    names = ",".join(f'"{PREFIX}{page:02}"' for page in sorted(set(pages) - {-1}))
    wed = (base.ROOT / "banks" / AREA / f"{AREA}.WED").read_bytes()
    width, height, _, _, _, tilemap, lookup = struct.unpack_from(
        "<HH8sHHII", wed, struct.unpack_from("<I", wed, 16)[0]
    )
    assert (width, height) == (80, 60)
    classes = {}
    grid = []
    for cell in range(width * height):
        first, count, alternate = struct.unpack_from("<HHh", wed, tilemap + 10 * cell)
        indices = struct.unpack_from(f"<{count}H", wed, lookup + 2 * first)
        key = tuple(sorted({pages[index] for index in (*indices, alternate) if index >= 0} - {-1}))
        grid.append(str(classes.setdefault(key, len(classes) + 1)))
    class_table = ",".join("{" + ",".join(map(str, key)) + "}" for key in classes)
    probe = (MEASUREMENTS / "sonde.lua").read_text(encoding="utf-8").replace("AR1000", AREA)
    before_hd = '        snapshot("BeforeHD"..exitCount)'
    assert probe.count(before_hd) == 1
    probe = probe.replace(before_hd, before_hd + '''
        local view=ch.m_pEngineWorld.m_ptOriginalView
        write("BeforeHDView"..exitCount,string.format("%d %d",view.x,view.y))
        write("BeforeHDTick"..exitCount,now)''')
    target = (MEASUREMENTS / "priorite.lua").read_text(encoding="utf-8").replace("AR1000", AREA).replace("A1000", PREFIX)
    selected = '        Infinity_SetINIValue("MapPreloadAudit","Selected",string.format("%d %d %.1f %.1f",x,y,halfW,halfH))'
    assert target.count(selected) == 1
    target = 'local auditSelectionCount=0\n' + target.replace(selected, selected + '''
        auditSelectionCount=auditSelectionCount+1
        Infinity_SetINIValue("MapPreloadAudit","Selection"..auditSelectionCount,string.format("%d %d %d %d",x,y,submitted,EEex_Utility_GetMicroseconds()))''')
    continued = str(args.variant == "return").lower()
    return (
        f"\nlocal auditPageNames={{{names}}}\nlocal auditEnabled=false\n{probe}\n"
        f"local classes={{{class_table}}}\nlocal grid={{{','.join(grid)}}}\n"
        f"local auditContinueDuringReturn={continued}\n{target}\n"
    ).encode("utf-8")


def prepare(args):
    identity = base.prepare(args)
    if args.renderer == "dual":
        active = base.CLONE / "EEex_scripts/EEex_UncapFPS.lua"
        with active.open("ab") as script:
            script.write(probe_code(args))
    return identity


class RecenterCapture(runner.ui.Capture):
    def mark(self, label, action):
        if label == "recenter":
            super().mark("recenter-first", lambda: runner.ui.click(*FIRST_CLICK))
            time.sleep(.28)
            action = lambda: runner.ui.click(*LAST_CLICK)
        super().mark(label, action)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("label")
    cli.add_argument("variant", choices=("map", "return", "hd", "vanilla"))
    args = cli.parse_args()
    args.area = AREA
    args.renderer = {"map": "dual", "return": "dual", "hd": "fast", "vanilla": "stock"}[args.variant]
    args.zoom = "on"
    args.pan = True
    args.stable_files = False
    args.notes = args.marker = None
    args.clicks = [FIRST_CLICK, LAST_CLICK]
    runner.prepare = prepare
    runner.ui.Capture = RecenterCapture
    runner.run(args)
