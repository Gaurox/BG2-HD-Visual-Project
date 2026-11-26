"""Join the private engine counters, capture and HD first-draw records for AR1000."""
import argparse
import csv
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"map-opening-vanilla-20261126-v1"))
from sessions import measure
from visuel import panned_terrain


def row(root, label):
    data = measure(root, label)
    data["start_full_scan"] = label.startswith("pre_on")
    data["target_scan_mode"] = ("map_and_return" if label.startswith("pre_close")
                                else "map_only" if "target" in label or label == "pre_on_quick"
                                else "off")
    assert data["bank_switches"] == "vanilla/HD/vanilla/HD"
    assert data["map1_box"] != data["map2_box"]
    probe_path = root/(label+"-preload.json")
    probe = json.loads(probe_path.read_text())
    assert "Error" not in probe and "TargetError" not in probe
    markers = json.loads((root/(label+"-zone")/"events.json").read_text())["events"]
    e = {r["label"]: r for r in markers}
    def wall(name):
        return datetime.fromisoformat(e[name]["wall"]).replace(tzinfo=None)
    needed = set()
    for line in (root/(label+"-renderer.log")).read_text(encoding="utf-8-sig").splitlines():
        if "TILE_PAGE_DIAG" in line and wall("zone-close") <= datetime.fromisoformat(line[1:24]) < wall("zone2"):
            found = re.search(r"\bpvr=(A1000\d+)\s", line)
            if found:
                needed.add(found[1])
    data["not_resident_of_new_draws_at_exit"] = (len(needed & set(probe["Missing1"].split()))
                                                if "Missing1" in probe else "")
    if "BeforeMissing1" in probe:
        data["not_resident_of_new_draws_before_hd"]=len(needed & set(probe["BeforeMissing1"].split()))
    data["selection_to_escape_ms"] = round((e["zone-close"]["qpc"]-e["recenter"]["qpc"])/1e6, 1)
    if data["map2_box"]=="659/308/878/425":
        data["panned_hd_percent"] = panned_terrain(root,label)["closer_hd_pct"]
    data.update({k:v for k,v in probe.items() if "Missing" not in k})
    data["probe_sha256"]=hashlib.sha256(probe_path.read_bytes()).hexdigest()
    return data


if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("root",type=Path)
    cli.add_argument("labels",nargs="+")
    args=cli.parse_args()
    rows=[row(args.root,lab) for lab in args.labels]
    out=csv.DictWriter(sys.stdout,fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
    out.writeheader()
    out.writerows(rows)
