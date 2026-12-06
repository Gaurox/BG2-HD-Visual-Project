"""Assemble and verify the alpha.20 Windows ZIP from r16 and a prepared delta."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

from build_complete_candidate import (
    BUILD, CHECKS, DIST, MOD, RELEASE, ROOT, checksums, json_bytes, read, relative, require, sha,
)
from build_volume_candidate import WORKERS, transfer_entry, write_changed
from repack_local_candidate import verify_headers, verify_water_projection


VERSION = "0.1.0-alpha.20"
SPLASH = "bg2hd/startup/BG2HD-Startup.png"


def assemble(stage, resume=False, *, revision="r17", parent_revision="r16", version=VERSION,
             receipt_name=None,
             output_directory=None,
             builder="tools/prepare_alpha20_post_r16.py --stage <stage> puis tools/assemble_alpha20_post_r16.py <stage>"):
    published_path = DIST / version / f"BG2HD-{version}-windows-local-{revision}.zip"
    output = published_path if output_directory is None else output_directory / published_path.name
    partial = output.with_suffix(".partial.zip")
    sidecar = output.with_suffix(".zip.sha256")
    receipt_root = RELEASE / "manifests" if output_directory is None else output_directory
    receipt = receipt_root / (receipt_name or f"local-archive-alpha.20-{revision}.json")
    require(not any(path.exists() for path in (output, sidecar, receipt)), f"Candidate already exists: {output}")
    require(partial.exists() == resume, f"Use --resume only with an existing complete partial ZIP: {partial}")

    parent = read(RELEASE / f"manifests/local-archive-alpha.20-{parent_revision}.json")["archive"]
    source = ROOT / parent["path"]
    delta = read(stage.with_name(stage.name + "-delta.json"))
    require(delta["parent_sha256"] == parent["sha256"],
            f"The staged delta must target the pinned {parent_revision}")
    wanted = {}
    for line in (stage / CHECKS).read_text(encoding="ascii").splitlines():
        digest, member = line.split("  ", 1)
        require(member not in wanted and re.fullmatch(r"[A-F0-9]{64}", digest),
                f"Invalid staged checksum: {member}")
        wanted[member] = digest
    changed = set(delta["projected_members"])
    removed = set(delta["removed_members"])
    staged = {path.relative_to(stage).as_posix() for path in stage.rglob("*") if path.is_file()}
    require(staged == changed | {CHECKS} and not changed & removed, "Staged inventory differs from the delta")
    build = read(stage / BUILD)
    require(build["renderer_dll_sha256"] == delta["renderer_sha256"], "Staged renderer differs")
    require(wanted.get("Install-BG2HD-GUI.exe") == build["visual_installer"]["sha256"],
            "The archive does not contain the pinned graphical installer")

    output.parent.mkdir(parents=True, exist_ok=True)
    print(f"Vérification du SHA-256 de {parent_revision}", flush=True)
    require(source.stat().st_size == parent["bytes"] and sha(source) == parent["sha256"],
            f"{parent_revision} differs from the pinned archive")
    with ZipFile(source) as base:
        original = checksums(base)
        require(removed <= original.keys() and set(wanted) == (original.keys() - removed) | changed,
                f"The archive inventory differs from {parent_revision} plus the staged delta")
        for member in wanted.keys() - changed:
            require(wanted[member] == original[member], f"Inherited hash changed: {member}")
        if not resume:
            print(f"Assemblage {revision} · {len(wanted) + 1} fichiers ZIP", flush=True)
            with ZipFile(partial, "x") as archive, ThreadPoolExecutor(WORKERS) as executor:
                for index, member in enumerate(sorted(wanted.keys() | {CHECKS}), 1):
                    if member in staged:
                        digest = sha(stage / CHECKS) if member == CHECKS else wanted[member]
                        write_changed(archive, member, stage / member, digest, executor)
                    else:
                        transfer_entry(base, archive, base.getinfo(member), fixed_timestamp=True)
                    if index % 5000 == 0:
                        print(f"{index} fichiers assemblés", flush=True)

    with ZipFile(partial) as archive:
        verify_headers(archive, wanted)
        verify_water_projection(archive, {}, wanted)
        names = archive.namelist()
        movies = sum(name.lower().endswith(".wbm") for name in names)
        custom_movies = sum(name.startswith("bg2hd/payload/map-") and name.lower().endswith(".mp4") for name in names)
        require(movies == build["movies"] == 37 and custom_movies == 35, "Unexpected video inventory")
        require(wanted[MOD + "content.json"] == build["content_manifest_sha256"], "Content manifest hash differs")

    print("Contrôle des SHA-256 de tous les membres et des contrats de l’installateur", flush=True)
    subprocess.run(["pwsh", "-NoProfile", "-File", str(RELEASE / "tools/Test-BG2HD-Phase6BPackage.ps1"),
                    "-ArchivePath", str(partial)], check=True)
    print(f"Calcul du SHA-256 du ZIP {revision}", flush=True)
    digest = sha(partial)
    result = {
        "schema_version": 1,
        "version": version,
        "revision": revision,
        "package_kind": build["package_kind"],
        "parent": {"revision": parent_revision, "sha256": parent["sha256"]},
        "builder": builder,
        "archive": {
            "path": relative(published_path),
            "sha256": digest,
            "bytes": partial.stat().st_size,
            "members": len(names),
            "content_entries": build["content_entries"],
            "changed_members_from_parent": len(changed),
            "removed_members_from_parent": len(removed),
        },
        "installer_gui": build["visual_installer"],
        "renderer_sha256": build["renderer_dll_sha256"],
        "startup_splash": {"path": SPLASH, "sha256": wanted[SPLASH]},
        "qualification": {
            "packaged_payload": "Phase6B, SHA-256 de tous les membres, 188 pages eau Route 2, 37 WBM et 35 MP4 personnalisés.",
            "packaged_steam_lifecycle": delta["steam_lifecycle"],
            "public_distribution": "blocked",
        },
        "release_manifest_in_archive": MOD + "release.json",
    }
    partial.rename(output)
    with sidecar.open("x", encoding="ascii") as stream:
        stream.write(f"{digest}  {output.name}\n")
    with receipt.open("xb") as stream:
        stream.write(json_bytes(result))
    print(json_bytes(result).decode(), end="", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("--resume", action="store_true", help="Verify and finalize an already assembled partial ZIP.")
    args = parser.parse_args()
    assemble(args.stage.resolve(), args.resume)
