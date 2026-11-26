"""Compare the AR0700 negative and positive fog-marker controls. Emit JSON to stdout."""

import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

import numpy as np
from qa_visuelle import load, masks

TRIALS = ("f_control1", "f_hidden", "f_positive", "f_control2")
SNAPSHOTS = ("map1", "map2", "terrain", "return")


def bounds(active):
    y, x = np.nonzero(active)
    return [int(x.min()), int(y.min()), int(x.max()), int(y.max())] if x.size else None


def markers(image):
    r, g, b = image.astype(np.int16).transpose(2, 0, 1)
    return (r > 180) & (b > 180) & (g < 70), (r - g > 35) & (b - g > 35)


def images_for_stage(root, stage):
    images = {t: load(root / f"{t}-{stage}.png") for t in TRIALS}
    is_map = stage.startswith("map")
    controls = [images["f_control1"], images["f_control2"]]
    areas = masks(controls[0], is_map, "AR0700")
    roi = areas["outside_edge_all" if is_map else "terrain_all"]
    lo = np.minimum(*controls).astype(np.int16)
    hi = np.maximum(*controls).astype(np.int16)
    summary = {}
    for trial, image in images.items():
        strong, dominant = markers(image)
        values = image.astype(np.int16)
        beyond = (np.maximum(lo - values, values - hi).max(axis=2) > 10) & roi
        diffs = {}
        for ref, other in zip(("control1", "control2"), controls):
            changed = (image != other).any(axis=2) & roi
            diffs[ref] = dict(pixels=int(changed.sum()), bounds=bounds(changed))
        summary[trial] = dict(
            point_350_120=image[120, 350].tolist(),
            high_magenta=int(strong.sum()), dominant=int(dominant.sum()),
            high_in_roi=int((strong & roi).sum()), dominant_in_roi=int((dominant & roi).sum()),
            diffs_in_roi=diffs, beyond_both_controls_10=int(beyond.sum()), bounds_beyond=bounds(beyond),
        )
    return dict(roi_pixels=int(roi.sum()), observations=summary)


def sequence(root, trial, event):
    with (root / f"{trial}-marker.csv").open(newline="") as f:
        rows = [{k:int(v) for k,v in r.items()} for r in csv.DictReader(f)]
    first, shut, second = [e["qpc"] for e in event]
    spans = {
        "before_first_M": (0, first),
        "first_M_0_500ms": (first, first + 500_000_000),
        "first_M_500ms_close": (first+500_000_000, shut),
        "close_to_second_M": (shut, second),
        "second_M_0_500ms": (second, second+500_000_000),
        "second_M_after_500ms": (second+500_000_000, float("inf")),
        "entire_sequence_including_boundary_samples": (0, float("inf")),
    }
    summaries = {}
    for period,(start,stop) in spans.items():
        inside = [r for r in rows if start <= r["qpc_start"] and r["qpc_end"] <= stop]
        assert inside, f"{trial}: missing samples in {period}"
        entry = {"samples":len(inside)}
        for key in ("high_magenta", "magenta_dominant"):
            values = [r[key] for r in inside]
            entry[key] = [min(values), max(values)]
        summaries[period] = entry
    return summaries


def draws(root, trial, event, hidden, positive):
    raw = (root / f"{trial}-renderer.log").read_bytes()
    time_m, time_close, _ = [datetime.fromisoformat(e["wall"]).replace(tzinfo=None) for e in event]
    by_period = {p:set() for p in ("before_M","first_M_to_close","after_first_close")}
    for line in raw.decode("utf-8").splitlines():
        if "TILE_PAGE_DIAG" not in line:
            continue
        m = re.search(r"\bpvr=(A0700\d+)\s", line)
        if m:
            time = datetime.fromisoformat(line[1:24])
            period = "before_M" if time < time_m else "first_M_to_close" if time < time_close else "after_first_close"
            by_period[period].add(m[1])
    all_drawn = set.union(*by_period.values())
    return dict(log_sha256=hashlib.sha256(raw).hexdigest(), positive_seen=positive in all_drawn,
                missing_hidden_over_run=sorted(hidden - all_drawn),
                periods={p:dict(unique_base_pages=len(ids), hidden_ids_seen=len(hidden & ids),
                                positive_seen=positive in ids) for p,ids in by_period.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    root = parser.parse_args().captures
    marker = json.loads((root.parent / "fog-marker/manifest.json").read_text(encoding="utf8"))
    hidden, positive = set(marker["hidden"]), marker["positive"]
    assert len(hidden) == 73 and positive not in hidden
    result = dict(marker_sha256=marker["marker_sha256"], positive=positive, marked_hidden_pages=len(hidden),
                  snapshots={}, sequences={}, draws={})
    for trial, expected in zip(TRIALS, ("control","hidden","positive","control")):
        meta = json.loads((root / f"{trial}-meta.json").read_text())
        assert meta["area"] == "AR0700" and meta["save"] == "000000040-test2" and meta["marker"] == expected
        event = json.loads((root / f"{trial}-zone/events.json").read_text())["events"]
        assert [e["label"] for e in event] == ["zone1","zone-close","zone2"]
        result["sequences"][trial] = sequence(root, trial, event)
        result["draws"][trial] = draws(root, trial, event, hidden, positive)
    for stage in SNAPSHOTS:
        result["snapshots"][stage] = images_for_stage(root, stage)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
