"""Verify the accepted map-opening candidate without staging or installing it."""

import argparse
import csv
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
MANIFESTS = ROOT / "releases/BG2-HD-Upscale/manifests"
CANDIDATE = MANIFESTS / "map-opening-release-candidate.json"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(path):
    return json.loads(path.read_bytes())


def digest(path, normalize=False):
    if normalize:
        return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest().upper()
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest().upper()


def pinned_file(entry):
    path = ROOT / entry["path"]
    if "sha256_lf" in entry:
        require(digest(path, normalize=True) == entry["sha256_lf"], f"Text hash differs: {path}")
    else:
        require(path.stat().st_size == entry["bytes"] and digest(path) == entry["sha256"], f"Binary hash differs: {path}")
    return path


def registry_files(registry):
    files = {}
    for row in registry["entries"]:
        wed, base, water = (row[k] for k in ("wed", "base_tis", "overlay"))
        names = [(wed["resref"] + ".WED", wed["sha256"]), (base["resref"] + ".TIS", base["sha256"]),
                 (water["tis_resref"] + ".TIS", water["tis_sha256"])]
        names.extend((page["resref"] + ".PVRZ", page["sha256"]) for page in base["pages"] + water["pages"])
        for name, sha256 in names:
            require(files.setdefault(name, sha256) == sha256, f"Conflicting registry file: {name}")
    return files


def verify(metadata_only=False, bundle=None):
    candidate = load(CANDIDATE)
    runtime, inputs, qa = (candidate[k] for k in ("runtime", "release_inputs", "portable_qa"))
    inventory = candidate["accepted_variant_inventory"]
    with pinned_file(inventory).open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    weds = {row["wed"] for row in rows}
    rain = {row["wed"] for row in rows if row["rain"] == "true"}
    detached = {row["wed"] for row in rows if row["bank"] == "route2-detached"}
    shared = {row["wed"]: row["hd_tis"] for row in rows if row["wed"] != row["hd_tis"]}
    repaired = {row["wed"]: int(row["secondary_refs_cleared"]) for row in rows if row["secondary_refs_cleared"] != "0"}
    require(len(rows) == len(weds) == inventory["count"] == qa["dry_pass"] == qa["terrain_switch_variants"] == 400
            and len({row["alias_tis"] for row in rows}) == len(weds), "Wrong dry or TIS inventory")
    require(set(runtime["rain_weds"]) == rain and len(rain) == qa["rain_pass"] == 61
            and qa["total_pass"] == len(rain) + len(weds), "Wrong rain or QA inventory")
    require(len(detached) == qa["detached_route2_variants"] == 63 and len(detached & rain) == qa["route2_wet_pass"] == 24
            and len(weds - detached) == qa["lua_slot_variants"] == 337, "Wrong receiver counts")
    require(shared == runtime["shared_hd_tis"] and repaired == runtime["repaired_secondary_refs"],
            "Wrong shared TIS or secondary reference repairs")
    require(all(row["dry_evidence"] and (bool(row["rain_evidence"]) == (row["wed"] in rain)) for row in rows),
            "Missing per-WED QA evidence")
    require(all(bool(row["generated_wed_sha256"]) == bool(row["slot"]) == (row["wed"] not in detached)
                for row in rows), "Wrong generated WED ownership")

    for record in inputs["source_fingerprints"] + inputs["water_shaders"]:
        pinned_file(record)
    reference = inputs["water_registry"]
    registry = load(pinned_file(reference))
    require(registry["version"] == reference["version"] == 3
            and len(registry["entries"]) == reference["identities"] == 188, "Wrong Route 2 registry")
    require({row["wed"]["resref"] for row in registry["entries"]} == detached
            and reference["weds"] == len(detached), "Route 2 WED set differs")
    assets = registry_files(registry)
    require(len(assets) == reference["resources"] == 526
            and sum(name.endswith(".PVRZ") for name in assets) == reference["exact_pvrz"] == 212,
            "Wrong protected Route 2 resource count")
    assemblies = load(ROOT / reference["canonical_map_assemblies"])
    require(assemblies["catalog"]["shared_tilesets"] == shared
            and {entry["area"] for entry in assemblies["variants"]} | set(shared) == weds,
            "The 399 release assemblies and shared TIS do not cover the candidate")
    canonical = {(data["name"].upper(), data["sha256"]): data for entry in assemblies["variants"] for data in entry["files"]}
    source_weds = {entry["area"]: data["sha256"] for entry in assemblies["variants"]
                   for data in entry["files"] if data["name"].upper() == entry["area"] + ".WED"}
    for row in rows:
        require((row["hd_tis"] + ".TIS", row["hd_tis_sha256"]) in canonical, f"HD TIS source differs: {row['wed']}")
        require(source_weds.get(row["wed"], row["source_wed_sha256"]) == row["source_wed_sha256"],
                f"HD WED source differs: {row['wed']}")
    companion = load(ROOT / inputs["companion_selection"])
    repair = companion["assets"]
    proof = load(pinned_file({"path": repair["verification"], "sha256_lf": repair["verification_sha256_lf"]}))
    exterior = {name.upper() for name in proof["files"]}
    require(len(exterior) == repair["count"] and exterior.isdisjoint(assets),
            "The AR0204 exterior correction overlaps the protected Route 2 pages")
    renderer = inputs["renderer"]
    contract = f"IEE_WATER_ROUTE2_V1:{reference['sha256_lf']}:{registry['version']}:{len(registry['entries'])}"
    require(renderer["build_contract"] == contract
            and renderer["map_water_runtime_inherited_from_dll_sha256"] == assemblies["runtime"]["dll_sha256"],
            "Wrong acquired Route 2 renderer predecessor")
    for name, sha256 in sorted(assets.items()):
        record = canonical.get((name, sha256))
        require(record is not None, f"Canonical Route 2 resource missing: {name}")
        if not metadata_only:
            pinned_file({**record, "path": record["source"]})
    if not metadata_only:
        require(contract.encode("ascii") + b"\0" in pinned_file(renderer).read_bytes(), "Embedded renderer contract differs")

    shader_qa = inputs["release_shader_qualification"]
    require(shader_qa["status"] == "targeted-ingame-pass" and set(shader_qa["cases"]) ==
            {"AR1000/wet", "AR1000/dry", "AR3000/wet", "AR0413/dry"}, "Missing anti-flash shader integration coverage")
    if bundle:
        for record in qa["local_evidence"] + [shader_qa["evidence"]]:
            pinned_file(record)
        receipt = load(bundle / "map-opening.json")
        require(set(receipt["variants"]) == weds and not receipt["excluded"]
                and receipt["bif_aliases"] == qa["bif_aliases"] == 2805, "Generated candidate coverage differs")
        for row in rows:
            alias = bundle / "override" / f"{row['alias_tis']}.TIS"
            require(digest(alias) == row["alias_tis_sha256"], f"Generated alias differs: {alias.name}")
            if row["generated_wed_sha256"]:
                wed = bundle / "override" / f"{row['wed']}.WED"
                require(digest(wed) == row["generated_wed_sha256"], f"Generated WED differs: {wed.name}")
        for name, sha256 in inputs["generated_runtime_reference"].items():
            require(digest(bundle / name) == sha256, f"Generated reference differs: {name}")
    print(f"Map-opening candidate: {len(weds)} dry, {len(rain)} rain, {len(detached)} Route 2 WEDs, {len(assets)} protected resources.")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--metadata-only", action="store_true", help="skip physical assembly and retained DLL hashes")
    cli.add_argument("--bundle", type=Path, help="optionally compare the exact local QA bundle")
    args = cli.parse_args()
    verify(args.metadata_only, args.bundle)
