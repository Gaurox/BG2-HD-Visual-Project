"""Repack beta.2 r4 with the verified impact renderer and ground web pack."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from build_volume_candidate import (
    BUILD, CHECKS, DLL, MOD, RELEASE, ROOT, ZIP_EPOCH, checksums, json_bytes,
    require, sha, transfer_entry, write_changed,
)
from prepare_beta1 import project_renderer
from project_patch_icons import OPTIMIZATION, RUNTIME, pin
from repack_local_candidate import verify_headers, verify_water_projection

VERSION = "0.1.0-beta.2"
REVISION = "r5"
WORK = ROOT / "build/beta2-r5"
BATCHES = ROOT / "effects/batches"
CONTOURS = BATCHES / "webentd-sdf-branches-20261206-v1/installation.json"
TIMING = BATCHES / "webentd-hold-final-pose-20261206-v1/installation.json"


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def project_effects(base, build, metadata, source_pack):
    old_files = load(CONTOURS)["old_files"]
    approved_files = load(TIMING)["files"]
    require(old_files.keys() == approved_files.keys(), "Effect file inventories differ")
    content_path = MOD + "content.json"
    content = json.loads(base.read(content_path))
    sources = {}
    found = set()
    delta = 0
    stage = WORK / "effects"
    stage.mkdir(parents=True, exist_ok=True)
    for row in content["entries"]:
        if not row["destination"].startswith("iee-assets/effects/"):
            continue
        name = Path(row["destination"]).name
        old = old_files[name]
        approved = approved_files[name]["installed_sha256"]
        require(name not in found and (row["sha256"], row["bytes"]) == (old["sha256"], old["bytes"]),
                f"Unexpected r4 content for {name}")
        found.add(name)
        if approved == old["sha256"]:
            continue
        local = stage / name
        if not local.exists():
            tmp = local.with_suffix(local.suffix + ".partial")
            shutil.copyfile(source_pack / name, tmp)
            require(sha(tmp) == approved, f"Dev pack file differs from the validated copy: {name}")
            tmp.rename(local)
        size = local.stat().st_size
        delta += size - row["bytes"]
        row.update(sha256=approved, bytes=size, source=local.relative_to(ROOT).as_posix(),
                   source_run=stage.relative_to(ROOT).as_posix())
        sources[f"bg2hd/payload/{row['payload_group']}/{name}"] = local
    require(found == set(old_files), "r4 content is missing effect files")
    metadata[content_path] = json_bytes(content)
    optimization = json.loads(metadata[OPTIMIZATION])
    for inventory in (optimization["installed"], build["installed_payload"]):
        inventory["content_bytes"] += delta
        inventory["by_kind"]["effect"] += delta
    optimization["effects"]["ground_web"] = "WEBENTD/Y31N096 SDF contours and final phase hold; validated in dev"
    metadata[OPTIMIZATION] = json_bytes(optimization)
    return sources, content


def package(renderer, effects):
    previous = load(RELEASE / "manifests/local-archive-beta.2-r4.json")
    parent = previous["archive"]
    source = ROOT / parent["path"]
    output = source.with_name(f"BG2HD-{VERSION}-windows-local-{REVISION}.zip")
    partial = output.with_suffix(".partial.zip")
    sidecar = output.with_suffix(".zip.sha256")
    receipt = RELEASE / f"manifests/local-archive-beta.2-{REVISION}.json"
    require(not any(p.exists() for p in (output, partial, sidecar, receipt)), "Release output already exists")
    require(source.stat().st_size == parent["bytes"] and sha(source) == parent["sha256"],
            "The parent archive differs from its manifest")
    require(pin(renderer)["sha256"] == load(CONTOURS)["renderer_sha256"],
            "The renderer differs from the one used for validation")

    with ZipFile(source) as base:
        build = json.loads(base.read(BUILD))
        require((build["version"], build["revision"], build["package_kind"]) ==
                (VERSION, "r4", "local-open-beta"), "Unexpected parent beta")
        build.update(revision=REVISION, source_archive_sha256=parent["sha256"], validated_in_game=False)
        metadata = {}
        project_renderer(base, build, metadata, renderer, VERSION, REVISION)
        runtime = json.loads(metadata[RUNTIME])
        runtime["beta_reporter"]["core_files"][Path(DLL).name] = build["renderer_dll_sha256"]
        runtime["renderer"]["effect_animation_runtime"]["ground_web"] = {
            "development_qa": "mage and druid spells validated at impact",
            "native_resources": ["WEBENTD", "WEBENTH"],
            "fixed_opening_handoff": ["WEBENTD", "Y31N096"],
        }
        metadata[RUNTIME] = json_bytes(runtime)
        files, content = project_effects(base, build, metadata, effects)
        metadata[BUILD] = json_bytes(build)
        metadata["BUILD-STATUS.txt"] = (
            f"BG2 HD Visual Project {VERSION} {REVISION}\nBETA LOCALE. Steam lifecycle pending.\n"
        ).encode()
        header, history = base.read("CHANGELOG.md").decode("utf-8-sig").split("\n", 1)
        metadata["CHANGELOG.md"] = (
            f"{header}\n\n## {VERSION} {REVISION}\n\n"
            "- Toile au sol en HD dès l’impact, contours affinés et déploiement stabilisé.\n"
            "- Préchargement des premières images du Piège à crâne, du Piège temporel et de la Colonne de feu.\n\n"
            + history.lstrip("\n")
        ).encode()
        original = checksums(base)
        rows = {f"bg2hd/payload/{r['payload_group']}/{Path(r['destination']).name}": r
                for r in content["entries"] if r["destination"].startswith("iee-assets/effects/")}
        expected = {**original, **{name: pin(data)["sha256"] for name, data in metadata.items()},
                    **{name: rows[name]["sha256"] for name in files}}
        require(set(expected) == set(original), "Release member inventory changed")
        installed = {}
        for row in sorted(content["entries"], key=lambda row: row["install_order"]):
            installed[row["destination"].lower()] = row
        require(len(installed) == build["installed_payload"]["destinations"] and
                sum(r["bytes"] for r in installed.values()) == build["installed_payload"]["content_bytes"],
                "Installed content totals do not match")
        metadata[CHECKS] = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items())).encode("ascii")
        verify_water_projection(base, metadata, expected)
        with ThreadPoolExecutor(max_workers=8) as executor, ZipFile(partial, "x") as archive:
            for index, name in enumerate(sorted(set(expected) | {CHECKS}), 1):
                if name in metadata:
                    info = ZipInfo(name, ZIP_EPOCH)
                    info.external_attr = base.getinfo(name).external_attr
                    archive.writestr(info, metadata[name], compress_type=ZIP_DEFLATED, compresslevel=6)
                elif name in files:
                    write_changed(archive, name, files[name], expected[name], executor)
                    print(f"Packaged and verified {name}", flush=True)
                else:
                    transfer_entry(base, archive, base.getinfo(name), fixed_timestamp=True)
                if index % 5000 == 0:
                    print(f"{index} ZIP members written", flush=True)

    with ZipFile(partial) as archive:
        verify_headers(archive, expected)
    subprocess.run(["pwsh", "-NoProfile", "-File", str(RELEASE / "tools/Test-BG2HD-Phase6BPackage.ps1"),
                    "-ArchivePath", str(partial)], check=True)
    digest = sha(partial)
    record = {
        "schema_version": 1, "version": VERSION, "revision": REVISION,
        "package_kind": build["package_kind"], "beta_final_local": True,
        "parent": {"revision": "r4", "sha256": parent["sha256"]},
        "builder": "tools/prepare_beta2_r5.py --renderer <dll> --effect-pack <dir>",
        "archive": {
            "path": output.relative_to(ROOT).as_posix(), "sha256": digest,
            "bytes": partial.stat().st_size, "members": len(expected) + 1,
            "content_entries": len(content["entries"]),
            "changed_or_added_members_from_parent": sum(original[n] != s for n, s in expected.items()) + 1,
            "removed_members_from_parent": 0,
        },
        "installer_gui": previous["installer_gui"], "uninstaller_gui": previous["uninstaller_gui"],
        "uninstaller_console_sha256": previous["uninstaller_console_sha256"],
        "renderer_sha256": build["renderer_dll_sha256"], "beta_reporter": build["beta_reporter"],
        "startup_launcher": previous["startup_launcher"],
        "qualification": {
            "packaged_payload": "Phase6B and all ZIP member SHA-256 verified",
            "dev_ground_web": "validated in game", "packaged_steam_lifecycle": "pending",
            "public_distribution": "blocked",
        },
    }
    partial.rename(output)
    with sidecar.open("x", encoding="ascii") as file:
        file.write(f"{digest}  {output.name}\n")
    with receipt.open("xb") as file:
        file.write(json_bytes(record))
    print(f"{output.name}: {digest}", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--renderer", required=True, type=Path)
    parser.add_argument("--effect-pack", required=True, type=Path)
    args = parser.parse_args()
    package(args.renderer.read_bytes(), args.effect_pack)
