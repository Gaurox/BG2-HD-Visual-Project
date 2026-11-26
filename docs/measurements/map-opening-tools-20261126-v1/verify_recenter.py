"""Check AR0700's last selection and compare captured terrain with same-cadrage references."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys

import numpy as np


sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "docs/measurements/map-opening-vanilla-20261126-v1"))
from sessions import analyse, measure, presentation_windows, visual
from visuel import classify


def read_trial(root, label):
    output = measure(root, label)
    output["variant"] = json.loads((root / f"{label}-meta.json").read_text())["variant"]
    cap = root / f"{label}-zone"
    events = {e["label"]: e for e in json.loads((cap / "events.json").read_text())["events"]}
    with np.load(cap / "frames.npz", allow_pickle=False) as data:
        frames, span = data["im"], data["span"]
    lines = (root / f"{label}-renderer.log").read_text(encoding="utf-8-sig").splitlines()
    first, _ = analyse(root, label, "AR0700", 3)
    left, top, right, bottom = map(int, first["local_roi_xyxy"].split("/"))
    opening, _ = visual(frames[:, top:bottom, left:right], span, events["zone1"], events["recenter-first"]["qpc"], 3)
    output["first_visual_ms"] = opening["final_observed_ms"]
    output["first_visual_status"] = opening["visual_status"]
    window = next((b[2] for a, b in presentation_windows(lines)
                   if a[0] <= wall(events["zone1"]) < wall(events["recenter-first"]) < b[0] and b[1] == 0), None)
    # A five-second window ending before the first click isolates the opening.
    isolated = next((b[2] for a, b in presentation_windows(lines)
                     if opening["final_observed_ms"] is not None and b[1] == 0
                     and 0 <= (wall(events["zone1"]) - a[0]).total_seconds()
                     and opening["final_observed_ms"] / 1000 <= (b[0] - wall(events["zone1"])).total_seconds()
                     and b[0] < wall(events["recenter-first"])), None)
    output["first_window_max_ms"] = isolated if isolated is not None else window
    output["selection_to_escape_ms"] = round((events["zone-close"]["qpc"] - events["recenter"]["qpc"]) / 1e6, 2)
    output["between_clicks_ms"] = round((events["recenter"]["qpc"] - events["recenter-first"]["qpc"]) / 1e6, 2)
    if output["mode"] == "dual":
        counts = json.loads((root / f"{label}-preload.json").read_text())
        assert "Error" not in counts and "TargetError" not in counts, counts
        selections = [counts[k] for k in sorted(counts, key=lambda k: int(k[9:]) if re.fullmatch(r"Selection\d+", k) else 0)
                      if re.fullmatch(r"Selection\d+", k)]
        new_pages = {match[1] for line in lines if "TILE_PAGE_DIAG" in line
                     and wall(events["zone-close"]) <= datetime.fromisoformat(line[1:24]) < wall(events["zone2"])
                     and (match := re.search(r"\bpvr=(A0700\d+)\s", line))}
        output.update(selection_count=len(selections), selections=selections,
                      before_hd_view=counts.get("BeforeHDView1"),
                      last_selection_matches_return=bool(selections and counts.get("BeforeHDView1")==" ".join(selections[-1].split()[:2])),
                      misses_before_hd=len(new_pages & set(counts["BeforeMissing1"].split())),
                      pages_prepared=int(counts.get("TargetCreated", 0)),
                      worst_interval_after_prepare_ms=int(counts.get("TargetFollowingMaxUs", 0)) / 1000,
                      map_opening_comparison=classify(root, label, "07", "AR0700", "map1"))
    return output, frames[:, 28:165, 34:350], span, events


def wall(event):
    return datetime.fromisoformat(event["wall"]).replace(tzinfo=None)


def settled(trial):
    _, frames, span, events = trial
    again = events["zone2"]["qpc"]
    return frames[(span[:, 0] >= again - 350_000_000) & (span[:, 1] <= again - 120_000_000)].astype(np.int16)


def compare(trial, hd, vanilla):
    output, frames, span, events = trial
    assert output["map2_box"] == hd[0]["map2_box"] and output["map2_box"] == vanilla[0]["map2_box"]
    if output["variant"] == "return":
        assert output["last_selection_matches_return"] and output["selection_count"] == 2, output
    h, v, t = (settled(run) for run in (hd, vanilla, trial))
    hmed, vmed, tmed = (np.median(images, axis=0) for images in (h, v, t))
    mask = (np.ptp(h, axis=0) <= 3) & (np.ptp(v, axis=0) <= 3) & (np.abs(hmed - vmed) >= 10)
    assert mask.sum() >= 100, int(mask.sum())
    output["reference_pixels"] = int(mask.sum())
    output["settled_closer_hd_pct"] = round(100 * float((np.abs(tmed[mask] - hmed[mask]) < np.abs(tmed[mask] - vmed[mask])).mean()), 2)
    close = events["zone-close"]["qpc"]
    samples = np.flatnonzero((span[:, 0] >= close) & (span[:, 1] < events["zone2"]["qpc"]))
    series = frames[samples][:, mask].astype(np.int16)
    hd_error = np.abs(series - hmed[mask]).mean(axis=1)
    first_hd_draw = output["close_first_hd_diag_ms"]
    if first_hd_draw is not None:
        after_draw = np.flatnonzero(span[samples, 0] >= close + first_hd_draw * 1_000_000)
        if len(after_draw):
            first = after_draw[0]
            pixels = series[first]
            output["first_capture_after_hd_draw_ms"] = round((span[samples[first], 1] - close) / 1e6, 2)
            output["first_capture_closer_hd_pct"] = round(100 * float((np.abs(pixels - hmed[mask]) < np.abs(pixels - vmed[mask])).mean()), 2)
    consistent = np.flatnonzero(np.logical_and.accumulate((hd_error <= 3)[::-1])[::-1])
    if len(consistent):
        first_hd = consistent[0]
        observed = samples[first_hd]
        output["settled_hd_observed_ms"] = round((span[observed, 1] - close) / 1e6, 2)
        output["first_stable_hd_closer_hd_pct"] = round(100 * float((np.abs(series[first_hd] - hmed[mask]) < np.abs(series[first_hd] - vmed[mask])).mean()), 2)
        before_hd = np.flatnonzero(np.abs(series[:first_hd] - vmed[mask]).mean(axis=1) <= 3)
        if len(before_hd):
            output["final_view_vanilla_observed_ms"] = round((span[samples[before_hd[0]], 1] - close) / 1e6, 2)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("hd")
    parser.add_argument("vanilla")
    parser.add_argument("pilots", nargs="+")
    args = parser.parse_args()
    hd, vanilla = (read_trial(args.root, label) for label in (args.hd, args.vanilla))
    print(json.dumps([hd[0], vanilla[0], *[compare(read_trial(args.root, label), hd, vanilla) for label in args.pilots]], indent=2))
