"""Extract process-local burst evidence for both map openings, including the original log lines."""

import argparse
import hashlib
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

from analyse_zoom import records


def sha(data):
    return hashlib.sha256(data).hexdigest()


def wall(text):
    # Renderer timestamps are local and events contain their local UTC offset.
    return datetime.fromisoformat(text).replace(tzinfo=None)


def identifier(line):
    return int(re.search(r", event=(\d+),", line)[1])


def summary(view, demand):
    peak = max(range(len(view)), key=lambda i: float(view[i]["presentationMs"]))
    pages = [int(d["materializations"]) for d in demand]
    totals = {key: sum(int(v[key]) for v in view)
              for key in ("compressedCalls", "compressedBytes", "largeS3tcCalls", "largeS3tcBytes")}
    totals.update({key: sum(int(d[key]) for d in demand)
                   for key in ("materializations", "readOperations", "readBytes", "pvrCompressedUploadCalls")})
    totals.update({key: round(sum(float(d[key]) for d in demand), 3)
                   for key in ("demandMs", "textureGenerationMs", "pvrCompressedUploadMs")})
    v, d = view[peak], demand[peak]
    return dict(
        sampled_frames=len(view), first_view=view[0]["view"], last_view=view[-1]["view"],
        pages_by_sample=pages, all_observed_pages_in_first=(pages[0] == sum(pages)) if sum(pages) else None,
        sums=totals, peak=dict(offset_frame=v["offset:frame"], view=v["view"],
            presentation_ms=float(v["presentationMs"]), materializations=pages[peak],
            demand_ms=float(d["demandMs"]), gl_generation_cpu_ms=float(d["textureGenerationMs"]),
            gl_pvr_upload_cpu_ms=float(d["pvrCompressedUploadMs"]), read_bytes=int(d["readBytes"]),
            large_s3tc_bytes=int(v["largeS3tcBytes"])),
        max_gl_pvr_upload_cpu_ms=max(float(d["pvrCompressedUploadMs"]) for d in demand),
    )


def opening(lines, area, event, stop):
    start = wall(event["wall"])
    finish = start + timedelta(microseconds=(stop - event["qpc"]) / 1000)
    selected = []
    load = None
    for n, raw in enumerate(lines, 1):
        if not raw.startswith(b"["):
            continue
        if b"Map load telemetry:" in raw and b"engineLoad=" in raw:
            if wall(raw[1:24].decode("ascii")) <= start:
                load = (n, raw.decode("utf-8"))
        if not any(key in raw for key in (b"Map wide-view burst telemetry:", b"Map PVR demand phase telemetry:")):
            continue
        line = raw.decode("utf-8")
        if start <= wall(line[1:24]) <= finish:
            if f"area={area}," not in line:
                raise ValueError(f"{event['label']}: conflicting burst area in input window")
            selected.append(dict(line_number=n, sha256=sha(raw), text=line))
    if load is None or f"area={area}," not in load[1]:
        raise ValueError(f"{event['label']}: last loaded area missing or inconsistent")
    out = dict(key=event["label"], input_wall=event["wall"], input_qpc_ns=event["qpc"],
               window_end_wall_local=finish.isoformat(timespec="milliseconds"), window_end_qpc_ns=stop,
               active_area_line=load[0], bursts=selected)
    if not selected:
        return dict(out, status="no_burst_in_window")
    views = [x["text"] for x in selected if "Map wide-view burst telemetry:" in x["text"]]
    demands = [x["text"] for x in selected if "Map PVR demand phase telemetry:" in x["text"]]
    if len(views) != 1 or len(demands) != 1:
        return dict(out, status="ambiguous_or_incomplete_burst")
    vline, dline = views[0], demands[0]
    v, d = records(vline), records(dline)
    if (identifier(vline) != identifier(dline)
            or [s["offset:frame"] for s in v] != [s["offset:frame"] for s in d]
            or len(v) != int(re.search(r", frameCount=(\d+),", vline)[1])):
        raise ValueError(f"{event['label']}: incompatible sample identity or frame count")
    return dict(out, status="paired", event_id=identifier(vline), summary=summary(v, d))


def extract(root, label):
    base = root / f"{label}-zone"
    files = dict(metadata=root / f"{label}-meta.json", events=base / "events.json",
                 capture=base / "frames.npz", renderer=root / f"{label}-renderer.log")
    raw = {k: p.read_bytes() for k, p in files.items() if k != "capture"}
    hashes = {k: sha(v) for k, v in raw.items()}
    with files["capture"].open("rb") as capture:
        hashes["capture"] = hashlib.file_digest(capture, "sha256").hexdigest()
    with np.load(files["capture"], allow_pickle=False) as data:
        spans = data["span"]  # Only the timing member is inflated, leaving images untouched.
    meta = json.loads(raw["metadata"].decode("utf-8-sig"))
    if meta["label"] != label or any(not re.fullmatch("[0-9a-fA-F]{64}", meta[f"{k}_sha256"])
                                     for k in ("dll", "ini", "profile")):
        raise ValueError(f"{label}: inconsistent metadata or binary hash")
    events = json.loads(raw["events"].decode("utf-8-sig"))
    ev = events["events"]
    if (events.get("error") or len(spans) != events["frames"]
            or [e["label"] for e in ev] != ["zone1", "zone-close", "zone2"]
            or not spans[0, 0] < ev[0]["qpc"] < ev[1]["qpc"] < ev[2]["qpc"] < spans[-1, 1]
            or not wall(meta["start"]) <= wall(ev[0]["wall"]) < wall(ev[1]["wall"]) < wall(ev[2]["wall"])):
        raise ValueError(f"{label}: inconsistent capture or input sequence")
    lines = raw["renderer"].splitlines()
    signatures = [dict(line_number=i, text=b.decode("utf-8")) for i, b in enumerate(lines, 1)
                  if any(k in b for k in (b"Infinity Engine Enhancer initializing...",
                      b"Map load telemetry:", b"PVR libdeflate enabled at the native Demand decode boundary"))]
    windows = [opening(lines, meta["area"], ev[0], ev[1]["qpc"]),
               opening(lines, meta["area"], ev[2], int(spans[-1, 1]))]
    if all(w["status"] == "paired" for w in windows) and windows[0]["event_id"] >= windows[1]["event_id"]:
        raise ValueError(f"{label}: non-increasing renderer events")
    return dict(schema="bg2hd-map-opening-session-v1", trial=label, metadata=meta,
                files={k: {"path": p.relative_to(root).as_posix(), "sha256": hashes[k]} for k, p in files.items()},
                capture_timing=dict(frames=len(spans), first_qpc_ns=int(spans[0, 0]), last_qpc_ns=int(spans[-1, 1])),
                events=ev, renderer_signatures=signatures,
                tile_page_diag_lines=sum(b"TILE_PAGE_DIAG " in b for b in lines),
                scope="Totals and maxima cover reported presentations only. An 8-frame burst may end during zoom.",
                line_hash="SHA-256 of original UTF-8 line without CR/LF", openings=windows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("labels", nargs="+")
    parser.add_argument("--out", required=True, type=Path, help="new .json or .jsonl file")
    args = parser.parse_args()
    if len(set(args.labels)) != len(args.labels) or args.out.suffix.lower() not in (".json", ".jsonl"):
        parser.error("use unique labels and a .json/.jsonl destination")
    trials = [extract(args.captures, label) for label in args.labels]
    with args.out.open("x", encoding="utf-8", newline="\n") as dest:
        if args.out.suffix.lower() == ".jsonl":
            for trial in trials:
                print(json.dumps(trial, ensure_ascii=False, separators=(",", ":")), file=dest)
        else:
            json.dump(trials, dest, ensure_ascii=False, indent=2)
            dest.write("\n")


if __name__ == "__main__":
    main()
