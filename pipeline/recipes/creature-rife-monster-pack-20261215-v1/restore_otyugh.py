"""Reproduce the Steam-tested Otyugh delta from r11 and the original RIFE pack."""
import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
import run_creature_sprite_x2 as registry  # noqa: E402

CATALOG = "CreatureSprites-XN.catalog"
R11 = ROOT / "releases/BG2-HD-Upscale/release-inputs/creature-damaged-30fps-20261226-v1/creature-sprites"
RIFE = ROOT / ".work/creature-rife-monster-pack-20261215-v1"
BASE_SHA = "CD1EE87458FB9BBEBD8940C3906D1B3948AEE1DBB836D34A9097DD1C134DA09A"
RIFE_SHA = "1448BA968BF05D6B8FF72C86EDCBFA29A33344CBE3EC987F4F11C4FE300814EF"
TESTED_SHA = "A7C1C4373F12094DA481A12A08ED953EEFA525B88FF51856D00220244C5DA549"


def otyugh_routes(catalog):
    # Yochlol shares BAM names but uses a different palette and separate shards.
    return {entry["resref"]: entry for entry in catalog["directory"]
            if entry["animation_id"] == "0x7F08"}


def build(out: Path, base: Path, rife: Path) -> None:
    catalog = registry.read_sealed_catalog_index(base / CATALOG, BASE_SHA)
    original = registry.read_sealed_catalog_index(rife / CATALOG, RIFE_SHA)
    source = otyugh_routes(original)
    shards = catalog["shards"]
    components = catalog["components"]
    out.mkdir(parents=True, exist_ok=False)
    for ref, route in otyugh_routes(catalog).items():
        index = route["shard_index"]
        donor = original["shards"][source[ref]["shard_index"]]
        if shards[index]["sha256"] == donor["sha256"]:
            continue
        component = components[route["component_index"]]
        if (component["shard_count"] != 1 or component["shard_start"] != index or
                sum(e["shard_index"] == index for e in catalog["directory"]) != 1):
            raise ValueError(f"{ref} is not exclusive to the Otyugh")

        filename = registry.catalog_shard_filename(donor["sha256"])
        data = (rife / "shards" / filename).read_bytes()
        if hashlib.sha256(data).hexdigest().upper() != donor["sha256"]:
            raise ValueError(f"Unexpected RIFE data for {ref}")
        (out / filename).write_bytes(data)
        shards[index] = dict(donor, index=index)
        for field in ("frame_count", "index_bytes", "registry_bytes"):
            component[field] = donor[field]
        entry = registry.catalog_shard_entry_bytes(shards[index], out / filename)
        component["digest"] = registry.catalog_component_digest(catalog["scale"], [entry])
        print(ref, filename)

    registry.write_registry_catalog_index(
        out / CATALOG, catalog["scale"], catalog["animations"], components, shards,
        catalog["directory"], [c["digest"] for c in components], {},
    )
    registry.read_sealed_catalog_index(out / CATALOG, TESTED_SHA)
    print(CATALOG, TESTED_SHA)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New directory for the catalog and nine registries")
    parser.add_argument("--base", type=Path, default=R11)
    parser.add_argument("--rife", type=Path, default=RIFE)
    args = parser.parse_args()
    build(args.out, args.base, args.rife)
