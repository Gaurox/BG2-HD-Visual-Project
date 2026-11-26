"""Summarize private AR1000 return trials against their settled HD captures."""

import argparse
import csv
import json
from pathlib import Path
import re
import sys

import numpy as np


sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "docs/measurements/map-opening-preload-20261126-v1"))
from mesurer import row


def captured_return(root, label):
    capture = root / f"{label}-zone"
    events = {event["label"]: event["qpc"] for event in json.loads((capture / "events.json").read_text())["events"]}
    close, again = events["zone-close"], events["zone2"]
    with np.load(capture / "frames.npz", allow_pickle=False) as archive:
        frames = archive["im"][:, 28:165, 34:350].astype(np.int16)
        spans = archive["span"]
    settled = (spans[:, 0] >= again - 350_000_000) & (spans[:, 1] <= again - 120_000_000)
    assert settled.sum() >= 5
    during = (spans[:, 0] >= close) & (spans[:, 1] < again)
    return frames[settled], frames[during], (spans[during, 1] - close) / 1e6


def paired_return(root, reference, candidate):
    a, _, _ = captured_return(root, reference["trial"])
    b, frames, times = captured_return(root, candidate["trial"])
    assert reference["map2_box"] == candidate["map2_box"]
    stable = (np.ptp(a, axis=0) <= 3) & (np.ptp(b, axis=0) <= 3)
    expected = np.median(a[:, stable], axis=0)
    assert stable.sum() > 10000
    delta = np.abs(np.median(b[:, stable], axis=0) - expected)
    errors = np.abs(frames[:, stable] - expected).mean(axis=1)
    reaches_hd = (errors <= 0.1) & (times >= candidate["close_first_hd_diag_ms"])
    stable_from = np.flatnonzero(np.logical_and.accumulate(reaches_hd[::-1])[::-1])
    candidate["paired_stable_pixels"] = int(stable.sum())
    candidate["paired_stable_max_abs"] = round(float(delta.max()), 2)
    candidate["stable_hd_ms"] = round(float(times[stable_from[0]]), 2) if stable_from.size else None


def measure(root, label):
    data = row(root, label)
    metadata = json.loads((root / f"{label}-meta.json").read_text())
    data["variant"] = metadata["variant"]
    data["target_scan_mode"] = "map_and_return"
    data["logical_cpu_mask"] = "/".join(map(str, metadata.get("logical_cpus", []))) or "all"
    data["destination"] = "northwest" if "north" in label else "southeast"
    log = (root / f"{label}-renderer.log").read_text(encoding="utf-8-sig")
    fps = [float(match) for match in re.findall(r"Frame presentation perf: [^\n]* cadence=([\d.]+)fps", log)]
    assert any(29 <= value <= 31 for value in fps), (label, fps)
    data["confirmed_fps_last_four_windows"] = "/".join(map(str, fps[-4:]))
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("labels", nargs="+")
    args = parser.parse_args()
    rows = [measure(args.root, label) for label in args.labels]
    for data in rows:
        reference_variant = "single" if data["logical_cpu_mask"] == "all" else "budget"
        ref = next((r for r in rows if r["variant"] == reference_variant
                    and r["destination"] == data["destination"] and r["logical_cpu_mask"] == data["logical_cpu_mask"]), data)
        paired_return(args.root, ref, data)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
    writer.writeheader()
    writer.writerows(rows)
