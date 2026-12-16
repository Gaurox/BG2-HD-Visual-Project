"""Freeze the installed 30 fps creature catalog as release inputs (component 4200), without copying bytes.

Reads the Steam dev catalog, hard-links the catalog and exactly the shards it routes (stale sheets of earlier catalogs
stay behind) into releases/BG2-HD-Upscale/release-inputs/creature-sprites-30fps-<date>-v1/, re-hashes every file
against the sealed catalog and writes the tracked inventory
releases/BG2-HD-Upscale/manifests/sprite-inventories/creature-sprites-30fps-<catalog sha16>.json.
Read-only on the game. Refuses to overwrite a different existing file.

  py -3.11 -B pipeline/recipes/creature-rife-inventory-20261215-v1/release_inputs.py [--expect SHA256]
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT / "pipeline/scripts")]

import run_creature_sprite_x2 as registry  # noqa: E402
from workspace_paths import get_path  # noqa: E402

RELEASE = ROOT / "releases/BG2-HD-Upscale"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 22), b""):
            h.update(block)
    return h.hexdigest().upper()


def link(src: Path, dst: Path) -> None:
    if dst.exists():
        if os.path.samefile(src, dst):
            return
        raise SystemExit(f"{dst} exists and is another file")
    os.link(src, dst)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--expect", help="catalog SHA-256 that must be installed")
    cli.add_argument("--out", help="release input folder (default release-inputs/creature-sprites-30fps-<date>-v1)")
    args = cli.parse_args()
    game = Path(get_path("bg2ee_game_root", required=True))
    source = game / "iee-assets/creature-sprites"
    catalog = source / "CreatureSprites-XN.catalog"
    cat_sha = sha256(catalog)
    if args.expect and cat_sha != args.expect.upper():
        raise SystemExit(f"installed catalog {cat_sha[:16]} is not {args.expect[:16]}")
    index = registry.read_sealed_catalog_index(catalog, cat_sha)
    out = Path(args.out) if args.out else \
        RELEASE / f"release-inputs/creature-sprites-30fps-{datetime.date.today():%Y%m%d}-v1"
    out.mkdir(parents=True, exist_ok=True)
    link(catalog, out / catalog.name)
    shards = [(Path(s["registry"]).name, s) for s in index["shards"]]
    for name, _ in shards:
        link(source / name, out / name)

    def check(item):
        name, s = item
        path = out / name
        ok = path.stat().st_size == s["registry_bytes"] and sha256(path) == s["sha256"]
        return name, ok

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        bad = [n for n, ok in pool.map(check, shards) if not ok]
    if bad:
        raise SystemExit(f"{len(bad)} shards differ from the catalog, e.g. {bad[:3]}")
    animations = sorted(a["animation_id"] for a in index["animations"])
    inventory = dict(
        schema="creature-sprites-30fps-release-inventory-v1",
        component_id=4200, payload_group="sprites-approved-creatures-x2",
        destination_root="iee-assets/creature-sprites", scale=2,
        source_folder=out.relative_to(ROOT).as_posix(),
        catalog=dict(file=catalog.name, sha256=cat_sha, bytes=catalog.stat().st_size),
        animation_count=len(animations), animation_ids=animations,
        shard_count=len(shards), shard_bytes=sum(s["registry_bytes"] for _, s in shards),
        shards=[dict(file=n, sha256=s["sha256"], crc32=s["crc32"], bytes=s["registry_bytes"]) for n, s in shards],
    )
    target = RELEASE / f"manifests/sprite-inventories/creature-sprites-30fps-{cat_sha[:16]}.json"
    target.write_text(json.dumps(inventory, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in inventory.items() if k not in ("shards", "animation_ids")}, indent=1))
    print(target.relative_to(ROOT))


if __name__ == "__main__":
    main()
