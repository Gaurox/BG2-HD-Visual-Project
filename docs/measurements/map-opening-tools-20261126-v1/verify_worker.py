"""Join the native-demand phase counters and paired return captures."""

import argparse
import csv
from datetime import datetime
import json
from pathlib import Path
import re
import sys

from verify_30fps import measure, paired_return


def fields(line):
    return {key: float(value) for key, value in re.findall(r"\b(\w+)=([0-9.]+)", line)}


def delta(lines, signature, start, end):
    entries = [(datetime.fromisoformat(line[1:24]), fields(line)) for line in lines if signature in line]
    before = next((values for at, values in reversed(entries) if at < start), None)
    after = next((values for at, values in entries if at >= end), None)
    if before is None or after is None or before.get("generation") != after.get("generation"):
        return {}, {}
    return {key: round(after[key] - value, 3) for key, value in before.items() if key in after}, after


def trial(root, label):
    data = measure(root, label)
    meta = json.loads((root / f"{label}-meta.json").read_text())
    data["mode"] = meta["mode"]
    data["plan_pages"] = meta["plan_pages"]
    capture = root / f"{label}-zone/events.json"
    events = {e["label"]: datetime.fromisoformat(e["wall"]).replace(tzinfo=None)
              for e in json.loads(capture.read_text())["events"]}
    lines = (root / f"{label}-renderer.log").read_text(encoding="utf-8-sig").splitlines()
    start, end = events["recenter"], events["zone2"]
    demand, _ = delta(lines, "PVR demand phase telemetry (area total):", start, end)
    inflate, _ = delta(lines, "PVR inflate telemetry (area total):", start, end)
    data.update({f"return_{key}": demand[key] for key in (
        "materializations", "readOperations", "readBytes", "demandMs", "compressedUploadMs") if key in demand})
    data.update({f"return_{key}": inflate[key] for key in ("fastCalls", "fastMs", "nativeCalls", "nativeMs") if key in inflate})
    worker, after = delta(lines, "Map page B1: generation=", start, end)
    if data["mode"] in ("prepared", "ordered"):
        assert worker and worker["consumed"] > 0 and worker["rejected"] == 0, (label, worker)
        data["worker_peak_bytes"] = int(after["peakBytes"])
        data.update({f"worker_{key}": worker[key] for key in ("consumed", "misses", "crcMs", "copyMs")})
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("labels", nargs="+")
    args = parser.parse_args()
    rows = [trial(args.root, label) for label in args.labels]
    reference = next((r for r in rows if r["mode"] == "native"), rows[0])
    for data in rows:
        paired_return(args.root, reference, data)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
    writer.writeheader()
    writer.writerows(rows)
