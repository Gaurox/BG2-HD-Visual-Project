"""Join presentation-level CPU readiness and GPU residency to game inputs."""

import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import re

from verify_30fps import measure, paired_return


def wall(event):
    return datetime.fromisoformat(event["wall"]).replace(tzinfo=None)


def trial(root, label):
    summary = measure(root, label)
    meta = json.loads((root / f"{label}-meta.json").read_text())
    summary["mode"] = meta["mode"]
    summary["double_click"] = meta.get("double_click", False)
    events_path = root / f"{label}-zone/events.json"
    events = {e["label"]: e for e in json.loads(events_path.read_text())["events"]}
    lines = (root / f"{label}-renderer.log").read_text(encoding="utf-8-sig").splitlines()
    first = events.get("recenter-first", events["recenter"])
    selected, closed, reopened = map(wall, (first, events["zone-close"], events["zone2"]))
    detail, targets = [], []
    worker_before, worker_after = None, None
    for line in lines:
        if "Map page B1: generation=" in line:
            at = datetime.fromisoformat(line[1:24])
            counters = dict(re.findall(r"\b(\w+)=([0-9.]+)", line))
            if at < selected:
                worker_before = counters
            if at >= reopened and worker_after is None:
                worker_after = counters
        if "Map return trial" not in line:
            continue
        at = datetime.fromisoformat(line[1:24])
        fields = dict(re.findall(r"\b(\w+)=([\w.\-]+)", line))
        if not selected <= at < reopened:
            continue
        if "Map return trial target:" in line:
            targets.append(fields)
        if "Map return trial frame:" in line:
            record = dict(trial=label, close_relative_ms=round((at-closed).total_seconds()*1000, 3), **fields)
            for key in ("target", "cpuReady", "gpuResident", "submitted", "unresolved"):
                record[f"{key}_count"] = int(fields[key], 16).bit_count()
            detail.append(record)
    if detail:
        assert targets, detail
        last_generation = detail[-1]["generation"]
        latest = [f for f in detail if f["generation"] == last_generation]
        submitted = 0
        for frame in latest:
            submitted |= int(frame["submitted"], 16)
        summary.update(targets="/".join(f"{t['x']},{t['y']}@{t['generation']}" for t in targets),
                       candidate_pages=latest[-1]["target_count"],
                       cpu_ready_max=max(f["cpuReady_count"] for f in latest),
                       gpu_uploaded=submitted.bit_count(),
                       gpu_resident_last=(int(latest[-1]["gpuResident"], 16) | int(latest[-1]["submitted"], 16)).bit_count(),
                       unresolved_max=max(f["unresolved_count"] for f in latest),
                       upload_max_ms=max(float(f["callMs"]) for f in latest),
                       pump_max_ms=max(float(f["pumpMs"]) for f in latest),
                       pump_stopped=latest[-1]["stopped"])
    if worker_before and worker_after:
        for key in ("prepared", "hits", "misses", "consumed", "rejected", "failures"):
            summary[f"worker_{key}"] = int(worker_after[key]) - int(worker_before[key])
        summary["worker_peak_bytes"] = int(worker_after["peakBytes"])
    return summary, detail


def write_rows(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("labels", nargs="+")
    args = parser.parse_args()
    results = [trial(args.root, label) for label in args.labels]
    summaries = [row for row, _ in results]
    for row in summaries:
        reference = next((sample for sample in summaries if sample["mode"] == "native" and
                          sample["map2_box"] == row["map2_box"]), row)
        paired_return(args.root, reference, row)
    args.output.mkdir(parents=True, exist_ok=True)
    write_rows(args.output / "ar1000.csv", summaries)
    write_rows(args.output / "par-presentation.csv", [frame for _, frames in results for frame in frames])
