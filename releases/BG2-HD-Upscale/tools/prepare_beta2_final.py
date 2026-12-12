"""Repack the localized beta with the final Windows launchers and feedback UI."""

import argparse
import json
from pathlib import Path
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from build_volume_candidate import (
    BUILD, CHECKS, RELEASE, ROOT, ZIP_EPOCH, checksums, json_bytes, require, sha,
    transfer_entry,
)
from prepare_alpha20_post_r16 import INSTALLER, OPTIONS, SELECT, compile_gui
from prepare_beta1 import REPORTER, project_renderer
from prepare_beta_localization import MESSAGES, read_catalog
from project_patch_icons import GUI, INTERFACE, LAUNCHER, OPTIMIZATION, RUNTIME, icon_frames, pin, project_patch_icons
from repack_local_candidate import verify_headers, verify_water_projection


VERSION = "0.1.0-beta.2"
REVISION = "r3"
GUI_UNINSTALLER = "Uninstall-BG2HD-GUI.exe"
BUILDER = "tools/prepare_beta2_final.py --renderer <dll> --launcher <exe> --reporter <exe>"
UPDATE_BUILDER = "tools/prepare_beta2_final.py --r4 --launcher <exe>"
DIST = RELEASE / "dist-local" / VERSION


def project(base, build, renderer, launcher, reporter):
    metadata = {name: (RELEASE / name).read_bytes() for name in (
        INSTALLER, MESSAGES, "README_EN.md", "README_FR.md", "docs/LOCALIZATION.md",
        "docs/INTERFACE_INSTALLATION_RELEASE.md",
    )}
    catalogs = read_catalog(metadata[MESSAGES])
    installer = compile_gui(base, metadata, DIST)
    uninstaller = compile_gui(base, metadata, DIST, uninstaller=True)
    icon = (RELEASE / "bootstrap/BG2HD.ico").read_bytes()
    for binary in (installer, uninstaller):
        require(all(resource in binary for resource in (
            metadata[INSTALLER], metadata[MESSAGES], base.read(SELECT), base.read(OPTIONS), icon,
        )), "Graphical launcher resources differ from the package")

    project_renderer(base, build, metadata, renderer, VERSION, REVISION)
    official_icon = (ROOT / "visuels/icones/BG2EE-icone-officielle-Steam.ico").read_bytes()
    project_patch_icons(base, build, metadata, launcher, installer,
                        include_icon_file=False, launcher_icon=official_icon)
    build["visual_uninstaller"] = pin(uninstaller)
    build["beta_reporter"] = {**build["beta_reporter"], **pin(reporter)}
    interface = json.loads(metadata[INTERFACE])
    interface["game_options"]["beta_reporting"] = build["beta_reporter"]
    interface["visual_uninstaller"] = {
        "archive_path": GUI_UNINSTALLER, "builder": "tools/Build-BG2HDGuiInstaller.ps1 -Uninstaller",
        "locales": list(catalogs), **build["visual_uninstaller"],
    }
    runtime = json.loads(metadata[RUNTIME])
    runtime["beta_reporter"]["core_files"].update({
        "Baldur.exe": pin(launcher)["sha256"],
        "InfinityEngine-Enhancer.dll": build["renderer_dll_sha256"],
        "BG2HD-BetaReport.exe": build["beta_reporter"]["sha256"],
    })
    header, history = base.read("CHANGELOG.md").decode("utf-8-sig").split("\n", 1)
    metadata.update({
        "BUILD-STATUS.txt": (
            f"BG2 HD Visual Project {VERSION} {REVISION}\nBETA FINALE LOCALE. Steam lifecycle pending.\n"
        ).encode(),
        "BETA-TEST.txt": (RELEASE / "docs/BETA-TEST.txt").read_bytes(),
        "CHANGELOG.md": (
            f"{header}\n\n## {VERSION} {REVISION}\n\n"
            "- Désinstallation graphique en 12 langues. Mode console conservé.\n"
            "- Icône officielle du jeu dans la barre des tâches.\n"
            "- Signalement au premier plan, réduction en plein écran et curseur main sur le bouton.\n\n"
            + history.lstrip("\n")
        ).encode(),
        INTERFACE: json_bytes(interface), RUNTIME: json_bytes(runtime),
        REPORTER: reporter, GUI_UNINSTALLER: uninstaller,
    })
    return metadata, list(catalogs)


def project_r4(base, build, launcher):
    launcher_pin = pin(launcher)
    icon = (ROOT / "visuels/icones/BG2EE-icone-officielle-Steam.ico").read_bytes()
    require(launcher.startswith(b"MZ") and all(frame in launcher for frame in icon_frames(icon)),
            "The launcher lacks the official Steam icon")
    require("BG2HD.BaldursGateIIEnhancedEdition".encode("utf-16le") in launcher,
            "Missing taskbar identity in the new launcher")

    runtime = json.loads(base.read(RUNTIME))
    require(runtime["startup_splash"]["launcher"] == pin(base.read(LAUNCHER)) and
            runtime["beta_reporter"]["core_files"]["Baldur.exe"] == runtime["startup_splash"]["launcher"]["sha256"],
            "The parent launcher pins disagree")
    runtime["startup_splash"]["launcher"] = launcher_pin
    runtime["beta_reporter"]["core_files"]["Baldur.exe"] = launcher_pin["sha256"]
    optimization = json.loads(base.read(OPTIMIZATION))
    splash_bytes = launcher_pin["bytes"] + runtime["startup_splash"]["image"]["bytes"]
    optimization["installed"]["startup_splash_bytes"] = splash_bytes
    build["installed_payload"]["startup_splash_bytes"] = splash_bytes

    catalog = read_catalog(base.read(MESSAGES))
    choices = next(option["choices"] for option in json.loads(base.read(OPTIONS))["options"]
                   if option["key"] == "custom-animations")
    require(len(choices) == 16 and {item["area"] for item in choices} <= catalog["en_US"].keys(),
            "Missing localized animation labels")
    installer = compile_gui(base, {INSTALLER: base.read(INSTALLER)}, DIST)
    require(all(base.read(member) in installer for member in (INSTALLER, SELECT, OPTIONS, MESSAGES)),
            "The graphical installer and packaged resources differ")
    build["visual_installer"] = pin(installer)

    header, history = base.read("CHANGELOG.md").decode("utf-8-sig").split("\n", 1)
    return {
        LAUNCHER: launcher, RUNTIME: json_bytes(runtime), OPTIMIZATION: json_bytes(optimization), GUI: installer,
        "BUILD-STATUS.txt": f"BG2 HD Visual Project {VERSION} r4\nBETA FINALE LOCALE. Steam lifecycle pending.\n".encode(),
        "CHANGELOG.md": (
            f"{header}\n\n## {VERSION} r4\n\n"
            "- Icône officielle sur le bouton de la barre des tâches Windows.\n"
            "- Libellés localisés pour les 16 animations personnalisées dans l’installateur graphique.\n\n"
            + history.lstrip("\n")
        ).encode(),
    }, list(catalog)


def package(parent_path, renderer, launcher, reporter, *, r4=False):
    revision, parent_revision = ("r4", "r3") if r4 else (REVISION, "r1")
    previous = json.loads((RELEASE / "manifests" / f"local-archive-beta.2-{parent_revision}.json").read_bytes())
    parent = previous["archive"]
    source = parent_path or ROOT / parent["path"]
    require(source.stat().st_size == parent["bytes"] and sha(source) == parent["sha256"],
            "The localized beta differs from its manifest")
    output = DIST / f"BG2HD-{VERSION}-windows-local-{revision}.zip"
    receipt = RELEASE / "manifests" / f"local-archive-beta.2-{revision}.json"
    partial = output.with_suffix(".partial.zip")
    sidecar = output.with_suffix(".zip.sha256")
    require(not any(path.exists() for path in (output, partial, sidecar, receipt)), "Output already exists")
    if not r4:
        require(reporter.startswith(b"MZ"), "Invalid beta reporter")

    with ZipFile(source) as base:
        build = json.loads(base.read(BUILD))
        require((build["version"], build["revision"], build["package_kind"]) ==
                (VERSION, previous["revision"], "local-open-beta"), "Unexpected parent beta")
        build.update(revision=revision, source_archive_sha256=parent["sha256"], validated_in_game=False)
        metadata, locales = (project_r4(base, build, launcher) if r4
                             else project(base, build, renderer, launcher, reporter))
        metadata[BUILD] = json_bytes(build)
        original = checksums(base)
        expected = {**original, **{name: pin(data)["sha256"] for name, data in metadata.items()}}
        changed = sum(original.get(name) != expected[name] for name in metadata)
        metadata[CHECKS] = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items())).encode("ascii")
        verify_water_projection(base, metadata, expected)
        with ZipFile(partial, "x") as archive:
            for index, name in enumerate(sorted(set(expected) | {CHECKS}), 1):
                if name in metadata:
                    info = ZipInfo(name, ZIP_EPOCH)
                    info.external_attr = base.getinfo(name).external_attr if name in base.NameToInfo else 0o644 << 16
                    archive.writestr(info, metadata[name], compress_type=ZIP_DEFLATED, compresslevel=6)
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
        "schema_version": 1, "version": VERSION, "revision": revision,
        "package_kind": build["package_kind"], "beta_final_local": True,
        "parent": {"revision": previous["revision"], "sha256": parent["sha256"]},
        "builder": UPDATE_BUILDER if r4 else BUILDER,
        "archive": {
            "path": output.relative_to(ROOT).as_posix(), "sha256": digest,
            "bytes": partial.stat().st_size, "members": len(expected) + 1,
            "content_entries": parent["content_entries"],
            "changed_or_added_members_from_parent": changed + 1, "removed_members_from_parent": 0,
        },
        "installer_gui": build["visual_installer"], "uninstaller_gui": {**build["visual_uninstaller"], "locales": locales},
        "uninstaller_console_sha256": build["uninstall_launcher_sha256"],
        "renderer_sha256": build["renderer_dll_sha256"], "beta_reporter": build["beta_reporter"],
        "qualification": {
            "packaged_payload": "Phase6B and all ZIP member SHA-256 verified",
            "packaged_steam_lifecycle": "pending", "public_distribution": "blocked",
        },
    }
    if r4:
        record["startup_launcher"] = {"path": LAUNCHER, **pin(launcher)}
    partial.rename(output)
    with sidecar.open("x", encoding="ascii") as file:
        file.write(f"{digest}  {output.name}\n")
    with receipt.open("xb") as file:
        file.write(json_bytes(record))
    print(digest, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parent", type=Path, help="Override the parent ZIP with another verified copy")
    parser.add_argument("--r4", action="store_true", help="Update the taskbar icon and installer labels on r3")
    parser.add_argument("--launcher", type=Path, required=True)
    parser.add_argument("--renderer", type=Path)
    parser.add_argument("--reporter", type=Path)
    args = parser.parse_args()
    if args.r4 and (args.renderer or args.reporter):
        parser.error("--r4 inherits the reporter and renderer from r3")
    if not args.r4 and not (args.renderer and args.reporter):
        parser.error("The r3 build requires --renderer and --reporter")
    package(args.parent, args.renderer.read_bytes() if args.renderer else None, args.launcher.read_bytes(),
            args.reporter.read_bytes() if args.reporter else None, r4=args.r4)
