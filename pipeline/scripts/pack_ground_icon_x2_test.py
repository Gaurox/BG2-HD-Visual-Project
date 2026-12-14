"""Pack a candidate ground-item x2 registry (body + cyan layers) for an in-game test.

Same IEEGIX2 format as build_ground_icon_x2_registry.py, without requiring a QA decision
and without touching the DLL. Output: icons/batches/<out_run>/GroundItems-X2.registry
and runtime.json, installed by Install-GroundIcon-X2-Registry-Test.ps1.
"""

import argparse
import hashlib
import json
import struct
from pathlib import Path

from build_ground_icon_x2_registry import read_rgba

ROOT = Path(__file__).resolve().parents[2]
BATCHES = ROOT / "icons/batches"


def outputs_by_role(run_id):
    descriptor = BATCHES / run_id / "run.json"
    run = json.loads(descriptor.read_text(encoding="utf-8"))
    if run["result"]["status"] != "completed" or not run["result"]["sealed"]:
        raise ValueError(f"{run_id}: sealed completed run required")
    return run["asset_ids"], {row["role"]: row for row in run["outputs"]}, descriptor


def build(body_run, cyan_run, out_run):
    assets, body, body_descriptor = outputs_by_role(body_run)
    cyan_assets, cyan, cyan_descriptor = outputs_by_role(cyan_run)
    if set(assets) != set(cyan_assets):
        raise ValueError("body and cyan runs cover different assets")
    asset_ids = sorted(assets)
    payload = bytearray(struct.pack("<8sI", b"IEEGIX2\0", len(asset_ids)))
    for asset in asset_ids:
        [body_role] = [role for role in body if role.startswith(f"{asset}:") and role.endswith("-x2-rgba")]
        size, rgba = read_rgba(body[body_role])
        outline_size, outline = read_rgba(cyan[f"{asset}:cyan-overlay-x2"])
        width, height = size
        if size != outline_size or width % 2 or height % 2 or not (2 <= width <= 256 and 2 <= height <= 256):
            raise ValueError(f"{asset}: invalid x2 geometry")
        payload.extend(struct.pack("<8sHH", asset.encode("ascii"), width // 2, height // 2))
        payload.extend(rgba)
        payload.extend(outline)
    run = BATCHES / out_run
    run.mkdir(parents=True)
    pack = run / "GroundItems-X2.registry"
    pack.write_bytes(payload)
    (run / "runtime.json").write_text(json.dumps({
        "schema": "bg2-ground-items-x2-registry-test-v1",
        "asset_ids": asset_ids,
        "sampler": "nearest",
        "body_run": (BATCHES / body_run).relative_to(ROOT).as_posix(),
        "body_run_sha256": hashlib.sha256(body_descriptor.read_bytes()).hexdigest(),
        "cyan_run": (BATCHES / cyan_run).relative_to(ROOT).as_posix(),
        "cyan_run_sha256": hashlib.sha256(cyan_descriptor.read_bytes()).hexdigest(),
        "registry": pack.relative_to(ROOT).as_posix(),
        "registry_sha256": hashlib.sha256(payload).hexdigest().upper(),
    }, indent=2) + "\n", encoding="utf-8")
    print(f"{len(asset_ids)} assets, {len(payload)} bytes: {pack.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("body_run", "cyan_run", "out_run"):
        parser.add_argument(name)
    args = parser.parse_args()
    for name in (args.body_run, args.cyan_run, args.out_run):
        if Path(name).name != name or not name.startswith("item-ground-"):
            parser.error("Provide item-ground-* directory names")
    build(args.body_run, args.cyan_run, args.out_run)


if __name__ == "__main__":
    main()
