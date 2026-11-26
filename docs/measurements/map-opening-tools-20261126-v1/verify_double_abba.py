"""Attribute exact presentation peaks for the paired two-click test."""

import argparse
import json
from pathlib import Path
import re

from verify_30fps import paired_return
from verify_dynamic import trial, write_rows


PHASES = (
    "demand", "open", "read", "resource_other", "inflate", "crc", "copy", "gl", "demand_other",
)
FIELDS = ("frame", "qpc", "interval_ms", "materialized", "invalid", *PHASES, "prepared")
BATCH = re.compile(r"Map return phase batch: frequency=(\d+), data=(.*)")


def presentation_rows(root, summary, submissions):
    label = summary["trial"]
    capture = root / f"{label}-zone/events.json"
    events = {e["label"]: e["qpc"] for e in json.loads(capture.read_text())["events"]}
    first, last, close, reopen = (events[key] for key in ("recenter-first", "recenter", "zone-close", "zone2"))
    assert first < last < close < reopen and summary["stable_hd_ms"] is not None
    stop = close + round(summary["stable_hd_ms"] * 1_000_000)
    rows = []
    log = (root / f"{label}-renderer.log").read_text(encoding="utf-8-sig")
    for batch in BATCH.finditer(log):
        frequency = int(batch[1])
        for sample in batch[2].removesuffix(";").split(";"):
            data = dict(zip(FIELDS, map(float, sample.split(":")), strict=True))
            qpc = round(data["qpc"] * 1_000_000_000 / frequency)
            if not first - 50_000_000 <= qpc <= reopen:
                continue
            data["trial"] = label
            data["frame"] = int(data["frame"])
            data["close_relative_ms"] = round((qpc - close) / 1e6, 3)
            data["stage"] = "first-click" if qpc < last else "last-click" if qpc < close else "return" if qpc <= stop else "settled"
            for name in PHASES:
                data[name + "_ms"] = round(data.pop(name) / 1e6, 4)
            data["non_demand_ms"] = round(data["interval_ms"] - data["demand_ms"], 4)
            del data["qpc"]
            rows.append(data)
    assert rows and rows[0]["close_relative_ms"] < 0 < rows[-1]["close_relative_ms"], label
    assert all(b["frame"] == a["frame"] + 1 for a, b in zip(rows, rows[1:])), label
    assert any(row["stage"] == "settled" for row in rows), label
    returned = [row for row in rows if row["stage"] == "return"]
    worst = max(returned, key=lambda row: row["interval_ms"])
    demand_peak = max(returned, key=lambda row: row["demand_ms"])
    summary["measured_peak_frame"] = worst["frame"]
    for name in ("interval_ms", "close_relative_ms", "materialized", "invalid", "non_demand_ms", *(phase + "_ms" for phase in PHASES)):
        summary[f"measured_peak_{name}"] = worst[name]
    summary["return_demand_peak_frame"] = demand_peak["frame"]
    for phase in PHASES:
        summary[f"return_total_{phase}_ms"] = round(sum(row[phase + "_ms"] for row in returned), 4)
        summary[f"return_demand_peak_{phase}_ms"] = demand_peak[phase + "_ms"]
    summary["between_clicks_ms"] = round((last - first) / 1e6, 2)
    if submissions:
        final = submissions[-1]["generation"]
        first_submission = next((int(row["frame"]) for row in submissions if row["generation"] == final and row["submitted_count"]), None)
        summary["first_native_upload_frame"] = first_submission
        if first_submission is not None:
            prior = [row for row in rows if row["stage"] in ("last-click", "return") and row["frame"] < first_submission]
            summary["peak_before_first_native_upload_ms"] = max((row["interval_ms"] for row in prior), default=None)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("labels", nargs="+")
    args = parser.parse_args()
    results = [trial(args.root, label) for label in args.labels]
    reference = next(row for row, _ in results if row["mode"] == "native")
    detail = []
    for summary, submissions in results:
        assert summary["dll"] == reference["dll"] and summary["double_click"], summary["trial"]
        paired_return(args.root, reference, summary)
        detail.extend(presentation_rows(args.root, summary, submissions))
    args.output.mkdir(parents=True, exist_ok=True)
    write_rows(args.output / "ar1000.csv", [row for row, _ in results])
    write_rows(args.output / "phases-par-presentation.csv", detail)
