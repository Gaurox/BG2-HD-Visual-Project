"""Measure camera transitions and bound their presentation intervals in private BG2 runs."""

import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "map-opening-verification-20261126-v1"))
from analyse_zoom import analyse, records, visual
from qa_visuelle import load, view_box


def presentation_windows(lines):
    reports = []
    for line in lines:
        if "Frame presentation perf: samples=" not in line:
            continue
        match = re.search(r"dropped=(\d+), .*?max=([\d.]+)ms", line)
        reports.append((datetime.fromisoformat(line[1:24]), int(match[1]), float(match[2])))
    return list(zip(reports, reports[1:]))


def measure(root, label):
    meta = json.loads((root / f"{label}-meta.json").read_text())
    capture = root / f"{label}-zone"
    events = {e["label"]: e for e in json.loads((capture / "events.json").read_text())["events"]}
    source = (root / f"{label}-renderer.log").read_bytes()
    lines = source.decode("utf-8-sig").splitlines()
    windows = presentation_windows(lines)
    with np.load(capture / "frames.npz") as frames:
        images, spans = frames["im"], frames["span"]
    one, two = analyse(root, label, meta["area"], 3)
    if "recenter" in events:
        left, top, right, bottom = map(int, one["local_roi_xyxy"].split("/"))
        initial, _ = visual(images[:, top:bottom, left:right], spans, events["zone1"], events["recenter"]["qpc"], 3)
        one.update(local_visual_status=initial["visual_status"], local_final_ms=initial["final_observed_ms"])
    output = dict(trial=label, area=meta["area"], mode=meta["renderer"],
                  dll=meta["dll_sha256"], ini=meta["ini_sha256"],
                  log_sha256=hashlib.sha256(source).hexdigest())
    load_pattern = re.compile(r"area=" + meta["area"] + r", engineLoad=([\d.]+)ms, totalDetour=([\d.]+)ms")
    area_load, = [m for line in lines if "Map load telemetry:" in line and (m := load_pattern.search(line))]
    output.update(engine_area_load_ms=float(area_load[1]), hooked_area_load_ms=float(area_load[2]))
    for name, event, result in (("first", "zone1", one), ("second", "zone2", two)):
        output[name+"_visual_status"] = result["local_visual_status"]
        output[name+"_visual_ms"] = result["local_final_ms"]
        output[name+"_burst_peak_ms"] = result["peak_present_ms"]
    box1, box2 = (view_box(load(root / f"{label}-map{n}.png")) for n in (1, 2))
    assert box1 and box2
    output.update(map1_box="/".join(map(str, box1)), map2_box="/".join(map(str, box2)))
    close = events["zone-close"]
    # The wide capture includes both cameras if a map click moved the viewport.
    end, _ = visual(images, spans, close, events["zone2"]["qpc"], 3)
    output["close_visual_status"] = end["visual_status"]
    output["close_visual_ms"] = end["final_observed_ms"]
    output["close_visual_plateau_ms"] = end["plateau_observed_ms"]
    start_open, start_close, start_again = [datetime.fromisoformat(events[e]["wall"]).replace(tzinfo=None)
                                            for e in ("zone1", "zone-close", "zone2")]
    area = meta["area"]
    page_name = re.compile(r"\bpvr=(" + area[0] + area[2:] + r"\d+)\s")
    observed = [(datetime.fromisoformat(line[1:24]), match[1]) for line in lines
                if "TILE_PAGE_DIAG" in line and (match := page_name.search(line))]
    for stage, start, stop in (("first", start_open, start_close), ("close", start_close, start_again)):
        seen = [(when, name) for when, name in observed if start <= when < stop]
        output[stage+"_logged_hd_base_pages"] = len({name for _, name in seen})
        output[stage+"_first_hd_diag_ms"] = round((seen[0][0]-start).total_seconds()*1000, 2) if seen else None
    for line in lines:
        if ("Map PVR demand phase telemetry:" in line and start_open <=
                datetime.fromisoformat(line[1:24]) < start_close and "sampleFields=" in line):
            framed = records(line)
            slow = max(framed, key=lambda r: float(r["demandMs"]))
            output["first_max_frame_demand_ms"] = float(slow["demandMs"])
            output["first_max_demand_frame_pages"] = int(slow["materializations"])
            output["first_max_demand_frame_slowest_page"] = slow["slowestResref"]
            break
    bank_trace = root / f"{label}-bank.log"
    if meta["renderer"] == "dual":
        switches = []
        for line in bank_trace.read_text().splitlines():
            match = re.match(r"(\d+) (\w+) (HD|vanilla) (true|false)/(\d)$", line)
            if match:
                assert match[2] == area
                switches.append((int(match[1]), match[3], match[4], match[5]))
        assert [(r[1], r[2], r[3]) for r in switches] == [("vanilla", "true", "1"), ("HD", "false", "0")]*2
        output["bank_trace_sha256"] = hashlib.sha256(bank_trace.read_bytes()).hexdigest()
        output["bank_switches"] = "/".join(r[1] for r in switches)
    for key, event, duration in (("first", events["zone1"], one["local_final_ms"]),
                                 ("close", close, end["final_observed_ms"])):
        if duration is None:
            continue
        start = datetime.fromisoformat(event["wall"]).replace(tzinfo=None)
        finish = start.timestamp() + duration/1000
        covering = [(a, b) for a, b in windows if a[0].timestamp() < finish and b[0] >= start]
        if (not covering or covering[0][0][0] > start or covering[-1][1][0].timestamp() < finish
                or any(b[1] for _, b in covering)):
            continue
        output[key+"_window_max_ms"] = max(b[2] for _, b in covering)
        output[key+"_window_start"] = covering[0][0][0].isoformat(timespec="milliseconds")
        output[key+"_window_end"] = covering[-1][1][0].isoformat(timespec="milliseconds")
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("labels", nargs="+")
    args = cli.parse_args()
    rows = [measure(args.root, label) for label in args.labels]
    writer = csv.DictWriter(sys.stdout, fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
    writer.writeheader()
    writer.writerows(rows)
