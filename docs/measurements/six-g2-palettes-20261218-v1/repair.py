"""Derive a catalogue for the six audited Monster G2 palette-bank mismatches."""
from __future__ import annotations

import argparse
import copy
import csv
import hashlib
import json
from pathlib import Path
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
import palette_compact_registry as compact
import run_creature_sprite_x2 as registry
from build_graphics_inventory import KeyIndex

TARGETS = {"0x7F43", "0x7F52", "0x7F53", "0x7F54", "0x7F55", "0x7F60"}
PARENT_SHA = "2090C2C76D5EC16F82536FBE477D0A5A925D14CFE9030829F08254544AB7C917"


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest().upper()


def native_palette(index: KeyIndex, name: str) -> bytes:
    raw = index.resolve(index.get(name.upper(), 1))
    start = 14 + struct.unpack_from("<I", raw, 14)[0]
    end = struct.unpack_from("<I", raw, 10)[0]
    if raw[:2] != b"BM" or struct.unpack_from("<H", raw, 28)[0] != 8 or end - start != 1024:
        raise ValueError(f"Unsupported native palette {name}")
    return raw[start:end]


def repair(game: Path, parent_path: Path, output: Path) -> dict:
    parent = registry.read_sealed_catalog_index(parent_path, PARENT_SHA)
    payload = output / "candidate"
    payload.mkdir(parents=True, exist_ok=True)
    index = KeyIndex(game)
    with (ROOT / "sprite/index/sprite_animations.csv").open(encoding="utf-8-sig", newline="") as stream:
        definitions = {r["animation_id"]: r for r in csv.DictReader(stream) if r["animation_id"] in TARGETS}
    assert set(definitions) == TARGETS
    palettes = {}
    for animation, row in definitions.items():
        ini = json.loads(row["ini_sections_json"])["monster"]
        palettes[animation] = (native_palette(index, ini["palette1"]), native_palette(index, ini["palette2"]))
    shards, components = copy.deepcopy(parent["shards"]), copy.deepcopy(parent["components"])
    entries, oracle = [], []
    selected = []
    for row in parent["directory"]:
        if row["animation_id"] not in TARGETS:
            continue
        prefix = definitions[row["animation_id"]]["resref"]
        if row["resref"] in {prefix + suffix for suffix in ("G2", "G21", "G22", "G23", "G24", "G25", "G26")}:
            selected.append(row)
    assert len(selected) == 42 and len({r["shard_index"] for r in selected}) == 42
    for row in selected:
        aid, ref, si, ci = (row[k] for k in ("animation_id", "resref", "shard_index", "component_index"))
        old = parent["shards"][si]
        component = components[ci]
        assert component["resource_count"] == component["shard_count"] == 1
        assert sum(r["shard_index"] == si for r in parent["directory"]) == 1
        raw = (game / old["registry"]).read_bytes()
        assert sha(raw) == old["sha256"] and zlib.crc32(raw) & 0xFFFFFFFF == old["crc32"]
        meta, planes = compact.expand_metadata(raw)
        assert struct.unpack_from("<8s6I", meta)[:4] == (b"IEECSXN\0", 7, 2, 1)
        assert meta[32:40].rstrip(b"\0").decode() == ref and struct.unpack_from("<I", meta, 80)[0] == 0
        before, after = palettes[aid]
        assert meta[84:1108] == before and before != after
        # Source palette is the live native indexed color bank; preserve every
        # index, fraction, partner, dimension, center, frame and cycle/annex.
        changed = meta[:84] + after + meta[1108:]
        zipped = zlib.compress(changed, 9)
        result = struct.pack("<8s4I", compact.MAGIC, 10, 2, len(zipped), len(changed)) + zipped + planes
        digest = sha(result)
        destination = payload / registry.catalog_shard_filename(digest)
        destination.write_bytes(result)
        check_meta, check_planes = compact.expand_metadata(result)
        assert check_meta == changed and check_planes == planes
        frames, ncycles = struct.unpack_from("<II", meta, 72)
        pos, offset = 2132, 0
        for _ in range(frames):
            width, height, _, _, transparent, codec, _, _, stored = struct.unpack_from("<HHhhBBBBI", meta, pos)
            fs, fc = struct.unpack_from("<IB", meta, pos + 560)
            assert transparent == 0 and codec in (0, 2) and fc in (0, 2)
            i = zlib.decompress(planes[offset:offset + stored]) if codec == 2 else planes[offset:offset + stored]
            fblob = planes[offset + stored:offset + stored + fs]
            f = zlib.decompress(fblob) if fc == 2 else fblob
            assert len(i) == width * height * 4 and (not f or len(f) == len(i))
            offset += stored + fs
            pos += 568
        assert offset == len(planes)
        cycles = []
        for _ in range(ncycles):
            n = struct.unpack_from("<I", meta, pos)[0]
            pos += 4
            cycles.append(struct.unpack_from(f"<{n}I", meta, pos))
            pos += n * 4
        assert pos == len(meta)
        if cycles[-1][:2] == (65535, 0xF30F):
            n = cycles[-1][2]
            assert len(cycles) == n * 2 + 1
            base, annex = cycles[:n], cycles[n:2*n]
        else:
            base, annex = cycles, [[65535] * len(cycle) for cycle in cycles]
        for cy, slots in enumerate(base):
            for slot, frame in enumerate(slots):
                assert frame < frames
                inter = annex[cy][slot]
                assert inter == 65535 or inter < frames
                oracle.append(f"{aid[2:]} {ref} {cy} {slot} {frame} {inter if inter != 65535 else -1}")
        new_leaf = shards[si]
        new_leaf.update(sha256=digest, crc32=zlib.crc32(result) & 0xFFFFFFFF,
                        registry_bytes=len(result), registry="iee-assets/creature-sprites/" + destination.name)
        component["digest"] = registry.catalog_component_digest(parent["scale"], [registry.catalog_shard_entry_bytes(new_leaf, None)])
        component["registry_bytes"] = len(result)
        entries.append(dict(animation=aid, resref=ref, index=si, component=ci, old_sha256=old["sha256"],
                            new_sha256=digest, frames=frames, bytes=len(result), path=destination.name))
        print(aid, ref, frames, digest[:16], flush=True)
    candidate = payload / "CreatureSprites-XN.catalog"
    result = registry.write_registry_catalog_index(candidate, parent["scale"], parent["animations"],
        components, shards, parent["directory"], [r["digest"] for r in components], {})
    sealed = registry.read_sealed_catalog_index(candidate, result["sha256"])
    assert sealed["directory"] == parent["directory"] and sealed["animations"] == parent["animations"]
    assert {i for i in range(len(shards)) if sealed["shards"][i] != parent["shards"][i]} == {r["index"] for r in entries}
    assert {i for i in range(len(components)) if sealed["components"][i] != parent["components"][i]} == {r["component"] for r in entries}
    assert all(sealed[k] == parent[k] for k in ("total_resources", "total_frames", "total_index_bytes", "scale"))
    (output / "probe-oracle.txt").write_text("\n".join(oracle) + "\n", encoding="ascii")
    receipt = dict(parent_sha256=PARENT_SHA, catalog_sha256=result["sha256"], changed_shards=entries,
        oracle_slots=len(oracle), frames=sum(r["frames"] for r in entries), unchanged_shards=len(shards)-42,
        unchanged_routes=len(parent["directory"]), source_index_fraction_planes_preserved=True)
    (output / "catalog-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--game", type=Path, required=True)
    parser.add_argument("--parent", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    receipt = repair(args.game, args.parent, args.out)
    print(json.dumps({k: v for k, v in receipt.items() if k != "changed_shards"}, indent=2))
