"""Measure two local-map openings from the GDI/QPC capture and a process-local renderer log."""

import argparse
import csv
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from qa_visuelle import load as load_snapshot, view_box


def mae(frame, reference):
    return float(np.abs(frame.astype(np.int16) - reference).mean())


def reference(frames, indices):
    # Five spaced samples suppress brief animation and transient GDI copies.
    picks = indices[np.linspace(0, len(indices) - 1, min(5, len(indices)), dtype=int)]
    return np.median(frames[picks], axis=0).astype(np.int16)


def visual(frames, span, event, stop, eps):
    origin = event["qpc"]
    begin = (span[:, 0] - origin) / 1e6
    end = (span[:, 1] - origin) / 1e6
    mid = (begin + end) / 2
    before = np.flatnonzero((end < 0) & (begin > -160))
    inside = np.flatnonzero((begin >= 0) & (span[:, 1] <= stop))
    if len(before) < 3 or len(inside) < 8:
        raise ValueError(f"{event['label']}: capture too short")
    tail = inside[mid[inside] >= mid[inside[-1]] - 150]
    if len(tail) < 3:
        raise ValueError(f"{event['label']}: incomplete final reference")
    terrain = reference(frames, before)
    target = reference(frames, tail)
    period = float(np.median(np.diff(mid[inside])))
    gap_limit = max(50.0, 3.0 * period)
    separation = mae(terrain, target)
    before_noise = max(mae(frames[i], terrain) for i in before)
    tail_noise = max(mae(frames[i], target) for i in tail)
    result = dict(
        key_qpc_ns=origin, key_wall=event["wall"], observation_ms=round(end[inside[-1]], 2),
        capture_count=len(inside), capture_period_ms=round(period, 2),
        capture_max_gap_ms=round(float(np.diff(mid[inside]).max()), 2),
        terrain_to_final_mae=round(separation, 2), terrain_noise_mae=round(before_noise, 2),
        final_noise_mae=round(tail_noise, 2), visual_mae_threshold=eps,
        visual_status="ok", first_change_low_ms=None, first_change_high_ms=None,
        last_outside_final_ms=None, final_observed_ms=None, plateau_observed_ms=None,
        plateau_start_ms=None, significant_changes=None,
    )
    if before_noise > eps or tail_noise > eps or separation <= 2 * eps:
        result["visual_status"] = "unstable_or_indistinct_reference"
        return result, target
    old = np.array([mae(frames[i], terrain) <= eps for i in inside])
    final = np.array([mae(frames[i], target) <= eps for i in inside])
    departures = np.flatnonzero(~old)
    outside = np.flatnonzero(~final)
    if not len(departures) or not final[-1]:
        result["visual_status"] = "no_verified_transition"
        return result, target
    j = int(departures[0])
    k = int(outside[-1] + 1) if len(outside) else 0
    # Full capture intervals bound uncertainty; a sample spanning the input was excluded.
    result.update(
        first_change_low_ms=round(begin[inside[j - 1]], 2) if j else 0.0,
        first_change_high_ms=round(end[inside[j]], 2),
        last_outside_final_ms=round(mid[inside[k - 1]], 2) if k else None,
        final_observed_ms=round(mid[inside[k]], 2),
    )
    # Frame similarity is measured against the last distinct state, allowing slow drift to count.
    # Count only sampled holds before visual completion; a gap in capture cannot prove a freeze.
    anchor = terrain
    start, previous = 0.0, 0.0
    longest, longest_start, changes = 0.0, 0.0, 0
    for i in inside[:k + 1]:
        moment = mid[i]
        gap = moment - previous > gap_limit
        changed = mae(frames[i], anchor) > eps
        if gap or changed:
            start = moment
            anchor = frames[i].astype(np.int16)
        if changed:
            changes += 1
        if moment - start > longest:
            longest, longest_start = moment - start, start
        previous = moment
    result.update(plateau_observed_ms=round(longest, 2), plateau_start_ms=round(longest_start, 2),
                  significant_changes=changes)
    return result, target


def records(line):
    schema, body = line.split("sampleFields=", 1)[1].split("; samples=[", 1)
    names = schema.split(",")
    entries = [dict(zip(names, v.split(","), strict=True)) for v in body.rstrip("]").split(";")]
    positions = [tuple(map(int, entry["offset:frame"].split(":"))) for entry in entries]
    if [p[0] for p in positions] != list(range(len(positions))) or any(
        b[1] != a[1] + 1 for a, b in zip(positions, positions[1:])
    ):
        raise ValueError("non-consecutive renderer samples")
    return entries


def renderer(lines, event, stop, area):
    # The wall timestamp is written before dispatch. Match report emission to this opening's
    # own interval; periodic 5-second summaries may cover both openings and cannot fill a miss.
    start = datetime.fromisoformat(event["wall"]).replace(tzinfo=None)
    finish = start + timedelta(microseconds=(stop - event["qpc"]) / 1000)
    selected = []
    for line in lines:
        if f"area={area}," not in line or "; samples=[" not in line:
            continue
        stamp = datetime.fromisoformat(line[1:24])
        if start <= stamp <= finish:
            selected.append(line)
    views = [s for s in selected if "Map wide-view burst telemetry:" in s]
    phases = [s for s in selected if "Map PVR demand phase telemetry:" in s]
    values = dict(renderer_status="no_burst_in_window", burst_event=None, burst_frames=None,
                  peak_present_ms=None, peak_frame=None, peak_view=None, last_view=None,
                  burst_materializations=None, peak_materializations=None,
                  burst_demand_ms=None, peak_demand_ms=None, peak_gl_upload_cpu_ms=None)
    if not views and not phases:
        return values
    if len(views) != 1 or len(phases) > 1:
        values["renderer_status"] = "ambiguous_or_incomplete_burst"
        return values
    view = records(views[0])
    event_id = re.search(r", event=(\d+),", views[0])[1]
    peak = max(range(len(view)), key=lambda i: float(view[i]["presentationMs"]))
    values.update(renderer_status="view_only", burst_event=event_id, burst_frames=len(view),
                  peak_present_ms=float(view[peak]["presentationMs"]),
                  peak_frame=view[peak]["offset:frame"], peak_view=view[peak]["view"],
                  last_view=view[-1]["view"])
    if not phases:
        return values
    demand = records(phases[0])
    if re.search(r", event=(\d+),", phases[0])[1] != event_id or (
        [s["offset:frame"] for s in demand] != [s["offset:frame"] for s in view]
    ):
        values["renderer_status"] = "phase_identity_mismatch"
        return values
    values.update(renderer_status="paired", burst_materializations=sum(int(s["materializations"]) for s in demand),
                  peak_materializations=int(demand[peak]["materializations"]),
                  burst_demand_ms=round(sum(float(s["demandMs"]) for s in demand), 3),
                  peak_demand_ms=float(demand[peak]["demandMs"]),
                  peak_gl_upload_cpu_ms=float(demand[peak]["pvrCompressedUploadMs"]))
    return values


def analyse(root, label, area, threshold):
    folder = root / f"{label}-zone"
    meta = json.loads((folder / "events.json").read_text(encoding="utf-8-sig"))
    with np.load(folder / "frames.npz", allow_pickle=False) as data:
        frames, span = data["im"], data["span"]
    if (meta.get("error") or len(frames) != meta["frames"] or span.shape != (len(frames), 2)
            or frames.ndim != 3 or np.any(span[:, 1] < span[:, 0]) or np.any(span[1:, 0] < span[:-1, 1])):
        raise ValueError(f"{label}: invalid capture")
    events = meta["events"]
    relevant = [e for e in events if e["label"] in ("zone1", "zone-close", "zone2")]
    if [e["label"] for e in relevant] != ["zone1", "zone-close", "zone2"]:
        raise ValueError(f"{label}: opening/closing markers missing or out of order")
    log_path = root / f"{label}-renderer.log"
    lines = log_path.read_text(encoding="utf-8-sig", errors="replace").splitlines() if log_path.exists() else []
    rows, targets = [], []
    for event, stop in [(relevant[0], relevant[1]["qpc"]), (relevant[2], int(span[-1, 1]))]:
        values, target = visual(frames, span, event, stop, threshold)
        stage = "map1" if event["label"] == "zone1" else "map2"
        png = root / f"{label}-{stage}.png"
        if not png.exists():
            png = root / f"{label}-zone-{stage[-1]}.png"
        values.update(local_roi_xyxy="", local_visual_status="snapshot_unavailable",
                      local_final_ms=None, local_final_eps1_ms=None, local_final_eps5_ms=None,
                      local_plateau_ms=None, local_change_high_ms=None)
        if png.exists():
            box = view_box(load_snapshot(png))
            if box is None:
                values["local_visual_status"] = "green_viewport_missing"
            else:
                # GDI captures screen (160,80,2240,1168), client (0,23,2560,1369).
                # Enlarge the final green camera rectangle by half its width on every side.
                x1, y1, x2, y2 = box
                pad = (x2 - x1) / 2
                left, right = (int(np.clip((x * 2560/1200 - 160) * 384/2240, 0, 384))
                               for x in (x1 - pad, x2 + pad + 1))
                top, bottom = (int(np.clip((23 + y * 1369/642 - 80) * 200/1168, 0, 200))
                               for y in (y1 - pad, y2 + pad + 1))
                roi = frames[:, top:bottom, left:right]
                values["local_roi_xyxy"] = f"{left}/{top}/{right}/{bottom}"
                local = visual(roi, span, event, stop, threshold)[0]
                values.update(local_visual_status=local["visual_status"], local_final_ms=local["final_observed_ms"],
                              local_plateau_ms=local["plateau_observed_ms"],
                              local_change_high_ms=local["first_change_high_ms"])
                for eps in (1, 5):
                    values[f"local_final_eps{eps}_ms"] = visual(roi, span, event, stop, eps)[0]["final_observed_ms"]
        telemetry = renderer(lines, event, stop, area)
        if not log_path.exists():
            telemetry["renderer_status"] = "log_missing"
        rows.append(dict(trial=label, opening=event["label"], **values, **telemetry))
        targets.append(target)
    distance = round(mae(*targets), 2)
    for row in rows:
        row["cold_to_warm_final_mae"] = distance
    return rows


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="contains <trial>-zone/ and <trial>-renderer.log")
    cli.add_argument("labels", nargs="+")
    cli.add_argument("--area", default="AR1000")
    cli.add_argument("--threshold", type=float, default=3.0, help="mean absolute green-channel difference (0–255)")
    cli.add_argument("--csv", type=Path, help="write a new CSV; default stdout")
    args = cli.parse_args()
    rows = [r for label in args.labels for r in analyse(args.root, label, args.area, args.threshold)]
    handle = args.csv.open("x", encoding="utf-8", newline="") if args.csv else sys.stdout
    try:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    finally:
        if args.csv:
            handle.close()


if __name__ == "__main__":
    main()
