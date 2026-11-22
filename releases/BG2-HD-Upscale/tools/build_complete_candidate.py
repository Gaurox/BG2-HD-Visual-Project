"""Build alpha.14 from the verified alpha.13 distribution without repacking unchanged members."""
from __future__ import annotations

from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
from zipfile import ZIP_STORED, ZipFile

from build_movie_candidate import put

ROOT = Path(__file__).resolve().parents[3]
RELEASE = ROOT / "releases/BG2-HD-Upscale"
DIST = RELEASE / "dist-local"
BASE = DIST / "alpha13-movies-20261122-v1/BG2HD-0.1.0-alpha.13-windows-local-alpha-deflate.zip"
RUN = DIST / "alpha14-complete-20261122-v2"
VERSION = "0.1.0-alpha.14"
OUT = RUN / f"BG2HD-{VERSION}-windows-local-alpha-deflate.zip"
MOD = "bg2hd/manifests/"
DLL = "bg2hd/renderer/InfinityEngine-Enhancer.dll"
TP2 = "bg2hd/bg2hd.tp2"
CHECKS = "checksums.sha256"
CONFIG = "bg2hd/tools/bg2hd-config.ps1"
BUILD = "BUILD-MANIFEST.json"
WATER = "pipeline/water/manifests/wtlake-timeline30-q070-20260912-v1.json"
STOCK_ICON_DLL = "884199B0EB22E01EC58900C25C68A8D660B0E4DE5374540D5930F6F94CCC574E"
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from workspace_paths import get_path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest().upper()


def json_bytes(data):
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode()


def read(path):
    return json.loads(path.read_bytes())


def relative(path):
    return path.relative_to(ROOT).as_posix()


def evidence(path):
    return {"path": relative(path), "sha256": sha(path)}


def icon_inputs(game):
    with (ROOT / "icons/index/processing.csv").open(newline="", encoding="utf-8-sig") as file:
        accepted = {r["asset_id"] for r in csv.DictReader(file)
                    if r["qa_state"] == "runtime-ingame-accepted"
                    and r["installation_state"] == "validated-installed"}
    icons = []
    for family, short, identifier, count, factor, key in (
        ("item-description", "item-description-x4", 4310, 976, 4, "EnableItemDescriptionX4"),
        ("item-ground", "item-ground-x2", 4320, 67, 2, "EnableGroundItemIconX2"),
    ):
        folder = ROOT / "icons/batches" / f"{short}-runtime-20261122-v1"
        manifest, receipt = folder / "runtime.json", folder / "installation.json"
        runtime, installed = read(manifest), read(receipt)
        decision = ROOT / (installed.get("qa_evidence") or installed["qa_decision"])
        qa = read(decision)
        registry = runtime["registry"]
        source = folder / registry if "/" not in registry else ROOT / registry
        target = f"iee-assets/icons/{source.name}"
        digest = runtime["registry_sha256"].upper()
        ids = {x if x.startswith("icons:") else f"icons:icon-{x.lower()}" for x in qa["asset_ids"]}
        require(qa["family"] == family and qa["qa_state"] == "runtime-ingame-accepted"
                and len(ids) == count and ids <= accepted, f"Unexpected icon QA coverage: {family}")
        require(installed["status"] == "validated-installed" and installed["asset_count"] == count
                and installed["manifest_sha256"].upper() == sha(manifest), f"Invalid icon receipt: {family}")
        receipt_hash = next(r["installed_sha256"] for r in installed["targets"] if r["relative_path"] == target)
        require(sha(source) == sha(game / target) == digest == receipt_hash.upper(), f"Icon bytes changed: {family}")
        require(runtime["sampler"] == ("linear" if factor == 4 else "nearest"), f"Unexpected filtering: {family}")
        icons.append(dict(id=identifier, label=f"icons-{short}", name=f"HD {family.replace('-', ' ')} icons (x{factor})",
                          kind="icon", scale=factor, model="SeedVR2-7B-LAB" if factor == 4 else "ReboutCX",
                          state="validated", dependencies=[0] if factor == 4 else [0, 4100], key=key,
                          source=source, destination=target, sha256=digest, assets=sorted(ids),
                          sampler=runtime["sampler"], receipt=evidence(receipt), qa=evidence(decision),
                          runtime=evidence(manifest), tested_renderer_sha256=runtime["dll_sha256"].upper()))
    require(set().union(*(set(icon["assets"]) for icon in icons)) == accepted, "Icon tracking differs from QA")
    dll = ROOT / "icons/batches/item-description-x4-runtime-20261122-v1/renderer.dll"
    require(sha(dll) == sha(game / Path(DLL).name) == STOCK_ICON_DLL, "Combined renderer is no longer exact")
    return icons, dll


def ui_inputs(game, baseline):
    tracking_path = ROOT / "interface/index/work-tracking.json"
    tracking = read(tracking_path)["resources"]
    remaining = [row for row in tracking if row["release"]["state"] != "confirmed-current-scope"]
    receipts = {ROOT / ref for row in remaining for ref in row["installation"].get("evidence", [])
                if ref.startswith("interface/integration/")}
    require(len(remaining) == 71 and len(receipts) == 8, "Unexpected UI scope")
    choices = defaultdict(list)
    for receipt in sorted(receipts):
        installed = read(receipt)["files"]
        directory = receipt.parent
        for record in read(directory / "assets.json"):
            name = record["asset"]
            destination = f"iee-assets/{name}"
            digest = record["sha256"].upper()
            matching_receipt = installed[destination]["installed_sha256"].upper()
            require(digest == matching_receipt, f"Atlas receipt differs from source record: {name}")
            choices[destination].append((directory / "assets" / name, digest))
    selected = []
    for destination, candidates in sorted(choices.items()):
        installed_hash = sha(game / destination)
        matches = [(p, h) for p, h in candidates if h == installed_hash and p.is_file()]
        require(matches and sha(matches[-1][0]) == installed_hash, f"Unbound installed atlas: {destination}")
        source, digest = matches[-1]
        selected.append((source, destination, digest))
    replacements = {dest for _, dest, _ in selected if dest.lower() in baseline}
    require(len(selected) == 71 and replacements == {"iee-assets/MAINMENU-MOS0181-x4.dxt5",
                                                       "iee-assets/MAINMENU-MOS0257-x4.dxt5"},
            "Unexpected UI atlas coverage/overrides")
    return selected, {
        "tracking": evidence(tracking_path),
        "existing_component_resrefs": 133,
        "installed_test_resources": {r["resref"]: r["qa"]["state"] for r in remaining
                                     if r["installation"]["state"] == "installed-for-ingame-test"},
        "menu_and_selector_review": {r["resref"]: r["qa"]["state"] for r in remaining
                                     if r["installation"]["state"] != "installed-for-ingame-test"},
        "receipts": [evidence(r) for r in sorted(receipts)],
        "ordered_overrides": sorted(replacements),
        "package_qa": "pending-ingame",
    }


def component(identifier, label, name, dependencies, state, reason=None):
    item = dict(id=identifier, label=label, name=name, status=state, depends_on=dependencies, payload_groups=[label])
    if reason:
        item["reason"] = reason
    return item


def config_commands(owner):
    command = ("powershell.exe -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass "
               "-File bg2hd/tools/bg2hd-config.ps1")
    path = f"bg2hd/state/renderer-config-{owner}.json"
    return (f"  AT_NOW bg2hd_config_result ~{command} -Action Apply -GameRoot . -Owner {owner} -StatePath {path}~\n"
            "  ACTION_IF bg2hd_config_result != 0 THEN BEGIN FAIL @19 END\n"
            f"  AT_UNINSTALL ~{command} -Action Restore -GameRoot . -Owner {owner} -StatePath {path}~\n")


def tp2_component(meta, rows, owns_config=False):
    lines = [f"BEGIN ~{meta['name']}~", f"  DESIGNATED {meta['id']}", f"  LABEL ~{meta['label']}~",
             "  REQUIRE_PREDICATE GAME_IS ~bg2ee~ @11"]
    lines += [f"  REQUIRE_COMPONENT ~bg2hd/bg2hd.tp2~ ~{dep}~ @14" for dep in meta["depends_on"]]
    parents = {parent.as_posix() for row in rows for parent in Path(row["destination"]).parents if parent != Path(".")}
    lines += [f"  MKDIR ~{folder}~" for folder in sorted(parents, key=lambda x: (x.count("/"), x))]
    lines += [f"  COPY_LARGE ~{payload(row)}~ ~{row['destination']}~" for row in rows]
    return "\n".join(lines) + "\n" + (config_commands(meta["label"]) if owns_config else "")


def payload(row):
    return f"bg2hd/payload/{row['payload_group']}/{Path(row['source']).name}"


def checksums(archive):
    expected = {}
    for line in archive.read(CHECKS).decode("utf-8-sig").splitlines():
        digest, name = line.split("  ", 1)
        require(name not in expected, f"Repeated checksum: {name}")
        expected[name] = digest.upper()
    require(len(archive.infolist()) == len(expected) + 1 and set(archive.namelist()) == set(expected) | {CHECKS},
            "Baseline ZIP inventory differs")
    return expected


def plan(base, base_sha):
    game = get_path("bg2ee_game_root", required=True)
    get = lambda name: json.loads(base.read(MOD + name + ".json"))
    release, contents, components = (get(n) for n in ("release", "content", "components"))
    renderer, runtime, movie = (get(n) for n in ("renderer-bundle", "runtime-compatibility", "movie-release-candidate"))
    rows = contents["entries"]
    require(release["version"] == "0.1.0-alpha.13" and len(rows) == 24830, "Wrong baseline release")
    destinations = {row["destination"].lower() for row in rows}
    ui, ui_review = ui_inputs(game, destinations)
    icons, dll = icon_inputs(game)
    dll_data = dll.read_bytes()
    water_contract = runtime["renderer"]["map_water_runtime"]
    require(all(any(s.encode(encoding) in dll_data for encoding in ("ascii", "utf-16le"))
                for s in (water_contract["build_contract"], "EffectSharedTiles-X4.bin", "AreaAnimations-X4.zip",
                          "EnableGameplayMenusX4", "EnableItemDescriptionX4", "EnableGroundItemIconX2")),
            "Renderer lacks required capability marker")
    reconciliation = {
        "schema_version": 1, "base_version": release["version"], "base_archive_sha256": base_sha,
        "icon_groups": [{k: v for k, v in item.items() if k != "source"} for item in icons],
        "ui": ui_review,
        "effects": {"decision": "retain-alpha13-approved-shared-tiles",
                    "release_resrefs": 733, "development_resrefs": 743, "non-selected_frame_difference": {"SPCSPRAI": 49},
                    "excluded_development_aliases": ["M3BASN", "M3BAST", "M3ENTN", "M3ENTT", "M3SPCS",
                                                     "M3SPCX", "MFR13B", "MFX06S", "MFX34R", "XMWN20"],
                    "evidence": evidence(ROOT / "effects/research/rgba-tile-sharing-20261121-v1/results-release.json")},
        "water": {"decision": "retain-alpha13-final-map-assemblies-and-shared-overlay",
                  "wet_weds": 63, "registry_fingerprint": water_contract["build_contract"],
                  "development_wtlake_trial": evidence(ROOT / WATER)},
        "movies": {"variant_qa_complete": 37, "exact_transcode_qa": "pending-ingame",
                   "evidence": evidence(ROOT / "video/index/qa-decisions/remaining-four-ingame-accepted-20261122-v1.json")},
    }
    receipt_path = "releases/BG2-HD-Upscale/manifests/release-reconciliation.json"
    source_tree = "git:f4dfa49f0:engine/InfinityEngine-Enhancer/source-patchee"
    files = renderer["files"]
    dll_record = next(r for r in files if r["path"] == Path(DLL).name)
    reconciliation["renderer"] = {"base_sha256": dll_record["sha256"], "sha256": STOCK_ICON_DLL,
                                  "source": relative(dll), "source_tree": source_tree}
    dll_record.update(bytes=len(dll_data), sha256=STOCK_ICON_DLL)
    renderer.update(bundle_id=f"iee-{VERSION}", source_tree=source_tree)
    renderer["build_environment"]["command"] = (
        "cmake --build engine/InfinityEngine-Enhancer/source-patchee/build-ground-icons-20261122-v1 "
        "--config Release --target InfinityEngine-Enhancer")
    binding = runtime["renderer"]
    binding["active_development_install"].update(bytes=len(dll_data), sha256=STOCK_ICON_DLL, qa_evidence=receipt_path)
    binding["reproducible_source_build"].update(source=source_tree, output_bytes=len(dll_data),
        output_sha256=STOCK_ICON_DLL, build_status="Local icon QA recorded. Combined clean-game lifecycle pending.")
    binding["publication_rule"] = "Clean-game, future-save and full-uninstall lifecycle tests remain pending."
    reconcile_bytes = json_bytes(reconciliation)
    water_contract.update(dll_sha256=STOCK_ICON_DLL, evidence={
        "path": receipt_path, "bytes": len(reconcile_bytes), "sha256": hashlib.sha256(reconcile_bytes).hexdigest().upper()})
    binding["effect_animation_runtime"]["storage_index"] = "EffectSharedTiles-X4.* and EffectTiles-X4.index retain alpha.13 release bytes."
    binding["icon_runtime"] = {item["label"]: {"scale": item["scale"], "sampler": item["sampler"],
        "asset_count": len(item["assets"]), "registry_sha256": item["sha256"]} for item in icons}
    runtime["owned_ini_keys"]["ui-selector-x4"] = {"Shaders": {"EnableSelectorX4": "true"}}
    for item in icons:
        runtime["owned_ini_keys"][item["label"]] = {"Shaders": {item["key"]: "true"}}

    config = base.read(CONFIG).decode("utf-8-sig")
    config, count = re.subn(r"\[ValidateSet\(([^\n]+)\)\] \[string\]\$Owner",
        lambda m: "[ValidateSet(" + m[1] + ", 'ui-selector-x4', " +
            ", ".join(f"'{i['label']}'" for i in icons) + ")] [string]$Owner", config)
    require(count == 1, "Could not extend configuration owner list")
    tp2 = base.read(TP2).decode("utf-8-sig").replace("\r\n", "\n")
    tp2, count = re.subn(r"(?m)^VERSION ~[^~]+~$", f"VERSION ~{VERSION}~", tp2)
    require(count == 1, "Missing baseline TP2 version")
    tp2, count = re.subn(r"(?m)(^  DESIGNATED 110\n(?:(?!^BEGIN ).*\n)*?)(?=\nBEGIN )",
                         lambda m: m[1] + config_commands("ui-selector-x4"), tp2)
    require(count == 1, "Could not locate selector TP2 component")

    binaries = {DLL: (dll, STOCK_ICON_DLL)}
    def add_rows(meta, candidates, kind, scale, model, qa_state):
        additions = []
        for source, dest, digest in candidates:
            entry = dict(component_id=meta["id"], component_label=meta["label"], payload_group=meta["label"],
                         kind=kind, area="UI", source=relative(source), source_run=relative(source.parent),
                         destination=dest, bytes=source.stat().st_size, sha256=digest, qa_status=qa_state,
                         scale=scale, model=model, install_order=meta["id"],
                         replaces_component_output=dest.lower() in destinations)
            member = payload(entry)
            require(member not in binaries, f"Duplicate replacement payload member: {member}")
            binaries[member] = (source, digest)
            additions.append(entry)
        rows.extend(additions)
        components["components"].append(meta)
        return additions

    ui_meta = component(125, "ui-installed-atlases-x4", "Retained interface atlases (x4, local candidate)",
                        [0, 110, 120], "blocked", "Final in-game coverage of the additional atlases is pending.")
    extra_tp2 = [tp2_component(ui_meta, add_rows(ui_meta, ui, "ui", 4, "SeedVR2-7B-LAB", "pending-ingame"))]
    for item in icons:
        meta = component(item["id"], item["label"], item["name"], item["dependencies"], item["state"])
        item_rows = add_rows(meta, [(item["source"], item["destination"], item["sha256"])],
                             item["kind"], item["scale"], item["model"], "validated")
        extra_tp2.append(tp2_component(meta, item_rows, owns_config=True))
    tp2 = tp2.rstrip() + "\n\n" + "\n".join(extra_tp2)
    components["components"].sort(key=lambda row: row["id"])
    require(set(map(int, re.findall(r"(?m)^  DESIGNATED (\d+)$", tp2))) == {c["id"] for c in components["components"]},
            "TP2 component inventory differs")
    contents.update(generated_by="tools/build_complete_candidate.py")
    release["version"] = VERSION
    release["manifest_files"].append("manifests/release-reconciliation.json")
    release["blocking_conditions"].extend(["additional-ui-atlases-final-ingame-qa-pending",
                                           "combined-renderer-and-icon-components-clean-game-lifecycle-pending"])
    release["content_scope"]["icons"] = "976 item descriptions x4 and 67 ground items x2, both user-accepted in game."
    release["content_scope"]["ui"] += " Component 125 carries 71 local atlases, with 69 new paths and two ordered overwrites."
    release["content_scope"]["excluded"] = [s for s in release["content_scope"]["excluded"] if s != "icons pending ingame QA"]
    release["content_scope"]["excluded"].extend(["mouse cursors, small inventory and spellbook icons",
                                                 "development-only effect aliases and the shared WTLAKE timeline trial"])
    blocks = {
        MOD+"content.json": json_bytes(contents), MOD+"components.json": json_bytes(components),
        MOD+"release.json": json_bytes(release), MOD+"renderer-bundle.json": json_bytes(renderer),
        MOD+"runtime-compatibility.json": json_bytes(runtime), MOD+"release-reconciliation.json": reconcile_bytes,
        MOD+"movie-release-candidate.json": json_bytes(movie), CONFIG: config.encode(), TP2: tp2.encode(),
        "BUILD-STATUS.txt": (f"BG2 HD Visual Project {VERSION}\nLOCAL CANDIDATE. Final validation pending.\n").encode(),
    }
    for name in ("README.md", "README_FR.md", "README_EN.md", "CHANGELOG.md", "KNOWN_ISSUES.md"):
        blocks[name] = (RELEASE / name).read_bytes()
    build = json.loads(base.read(BUILD))
    build.update(version=VERSION, source_archive_sha256=base_sha, content_entries=len(rows),
        archive_payload_files=sum(name.startswith("bg2hd/payload/") for name in base.namelist())+len(binaries)-1,
        content_manifest_sha256=hashlib.sha256(blocks[MOD+"content.json"]).hexdigest().upper(),
        renderer_dll_sha256=STOCK_ICON_DLL, validated_in_game=False, icons=1043, additional_ui_atlases=len(ui))
    blocks[BUILD] = json_bytes(build)
    return blocks, binaries


def build():
    require(not OUT.exists(), f"Candidate already exists: {OUT}")
    stage = OUT.with_suffix(".partial")
    require(not stage.exists(), f"Unfinished candidate exists: {stage}")
    base_sha = BASE.with_suffix(".zip.sha256").read_text(encoding="utf-8-sig").split()[0].upper()
    with ZipFile(BASE) as base:
        expected = checksums(base)
        original = {entry.filename: entry for entry in base.infolist()}
        blocks, binaries = plan(base, base_sha)
    print("Release projection resolved; copying verified alpha.13", flush=True)
    RUN.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256()
    with BASE.open("rb") as source, stage.open("xb") as target:
        for chunk in iter(lambda: source.read(16 << 20), b""):
            digest.update(chunk)
            target.write(chunk)
    require(digest.hexdigest().upper() == base_sha, "Baseline archive hash mismatch")
    changed = set(blocks) | set(binaries) | {CHECKS}
    with ZipFile(stage, "a") as archive:
        archive.filelist[:] = [entry for entry in archive.filelist if entry.filename not in changed]
        for name in changed:
            archive.NameToInfo.pop(name, None)
        for name, data in blocks.items():
            put(archive, name, data)
            expected[name] = hashlib.sha256(data).hexdigest().upper()
        for name, (path, target_hash) in binaries.items():
            archive.write(path, name, compress_type=ZIP_STORED)
            expected[name] = target_hash
        put(archive, CHECKS, "".join(f"{h}  {n}\n" for n, h in sorted(expected.items())).encode())
    with ZipFile(stage) as archive:
        require(checksums(archive) == expected, "Candidate archive directory differs from check list")
        for name, info in original.items():
            if name in changed:
                continue
            current = archive.getinfo(name)
            fields = ("header_offset", "CRC", "file_size", "compress_size", "compress_type")
            require(all(getattr(current, k) == getattr(info, k) for k in fields), f"Unchanged ZIP data moved: {name}")
        for name in changed - {CHECKS}:
            with archive.open(name) as stream:
                require(hashlib.file_digest(stream, "sha256").hexdigest().upper() == expected[name],
                        f"Archived candidate bytes differ: {name}")
        mirrored = {n.removeprefix(MOD): archive.read(n) for n in archive.namelist()
                    if n.startswith(MOD) and n.count("/") == 2 and n.endswith(".json")}
    print("Candidate ZIP verified; calculating final SHA-256", flush=True)
    result = dict(version=VERSION, base_archive_sha256=base_sha, sha256=sha(stage),
                  bytes=stage.stat().st_size, content_entries=len(json.loads(blocks[MOD+"content.json"])["entries"]),
                  archive_members=len(expected)+1, unchanged_archive_members=len(set(original)-changed),
                  icons=1043, additional_ui_atlases=71, ingame_validation="pending")
    stage.rename(OUT)
    OUT.with_suffix(".zip.sha256").write_text(f"{result['sha256']}  {OUT.name}\n", encoding="ascii")
    (RUN / "verification.json").write_bytes(json_bytes(result))
    for filename, data in mirrored.items():
        for dest in (RELEASE / "manifests" / filename, RELEASE / MOD / filename):
            if not dest.exists() or dest.read_bytes() != data:
                temp = dest.with_suffix(".json.partial")
                temp.write_bytes(data)
                temp.replace(dest)
    for path, data in ((TP2, blocks[TP2]), (CONFIG, blocks[CONFIG]), (DLL, binaries[DLL][0].read_bytes())):
        dest = RELEASE / path
        temp = dest.with_suffix(dest.suffix + ".partial")
        temp.write_bytes(data)
        temp.replace(dest)
    print(json.dumps(result, indent=2), flush=True)


if __name__ == "__main__":
    build()
