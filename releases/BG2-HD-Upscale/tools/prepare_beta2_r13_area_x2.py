"""Assemble beta.2 r13 x2 splash from r12 and the prepared Core/installer delta."""

import argparse
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from build_volume_candidate import BUILD, CHECKS, RELEASE, ROOT, checksums, json_bytes, require, sha, sha_bytes
from prepare_beta2_r6 import write_archive
from prepare_beta2_r11 import VERSION, archive_path, receipt_path
from project_bg2hd_options import CANDIDATE, UNINSTALL_GUI, project
from project_patch_icons import GUI


PARENT, REVISION, STARTUP, VARIANT = "r12", "r13", "splash", "x2"


def parent_inputs():
    receipt = json.loads(receipt_path(PARENT, STARTUP).read_bytes())
    source = ROOT / receipt["archive"]["path"]
    require(source.stat().st_size == receipt["archive"]["bytes"], "Parent ZIP size differs")
    return receipt, source


def projection(parent, parent_digest, workdir, *, gui_binaries=None):
    build = json.loads(parent.read(BUILD))
    require((build["version"], build["revision"], build["area_animation_variant"]) ==
            (VERSION, PARENT, VARIANT) and build["startup_launch"].startswith("splash"), "Unexpected parent")
    build.update(revision=REVISION, source_archive_sha256=parent_digest, validated_in_game=False)
    metadata = {}
    project(parent, build, metadata, workdir, gui_binaries=gui_binaries)
    history = parent.read("CHANGELOG.md").decode("utf-8-sig")
    header, rest = history.split("\n", 1)
    metadata["CHANGELOG.md"] = (
        header + f"\n\n## {VERSION} {REVISION} (animations de décor ×2, splash)\n\n"
        "- Installeur : agrandissement des sprites et animation à 30 i/s réglables séparément.\n"
        "- Premier lancement : plein écran pour un profil neuf, réglages existants conservés.\n"
        "- Options BG2 HD : panneau refondu, boutons alignés et polices chinoise, coréenne, russe et ukrainienne.\n"
        "- Sélecteur de jeu : alignement des trois boutons de pied.\n\n"
        + rest.lstrip("\n")
    ).encode("utf-8")
    metadata["BUILD-STATUS.txt"] = (
        f"BG2 HD Visual Project {VERSION} {REVISION} - x2 area animations, splash\n"
        "BETA LOCALE. Steam lifecycle pending.\n"
    ).encode("ascii")
    metadata[BUILD] = json_bytes(build)
    expected = checksums(parent)
    require(set(metadata) <= set(expected), "The delta must replace existing members only")
    expected.update({name: sha_bytes(data) for name, data in metadata.items()})
    return build, expected, metadata


def verify(path):
    receipt, source = parent_inputs()
    with ZipFile(source) as parent, ZipFile(path) as output:
        binaries = output.read(GUI), output.read(UNINSTALL_GUI)
        build, expected, _ = projection(parent, receipt["archive"]["sha256"], None, gui_binaries=binaries)
        require(checksums(output) == expected, "Checksums differ from the r13 projection")
        require(json.loads(output.read(BUILD)) == build, "Build manifest differs")
        require(len(output.namelist()) == len(expected) + 1 and set(output.namelist()) == set(expected) | {CHECKS},
                "Member inventory differs")
    print("BETA2_R13_AREA_X2_SPLASH=PASSED", flush=True)


def package(plan_only):
    receipt, source = parent_inputs()
    output = archive_path(REVISION, STARTUP)
    partial, sidecar = output.with_suffix(".partial.zip"), output.with_suffix(".zip.sha256")
    record_path = receipt_path(REVISION, STARTUP)
    parent_digest = receipt["archive"]["sha256"]
    if not plan_only:
        require(not any(path.exists() for path in (output, partial, sidecar, record_path)),
                "An r13 artifact already exists; preserve it and check its status")
        print("Vérification SHA-256 du parent r12", flush=True)
        require(sha(source) == parent_digest, "Parent r12 SHA-256 differs")

    with TemporaryDirectory(prefix="bg2hd-r13-", dir=output.parent) as workdir, ZipFile(source) as parent:
        build, expected, metadata = projection(parent, parent_digest, Path(workdir))
        print(f"{len(metadata)} membres projetés sur {len(expected) + 1}", flush=True)
        if plan_only:
            return
        write_archive(parent, partial, expected, metadata, {})

    subprocess.run(["pwsh", "-NoProfile", "-File", str(RELEASE / "tools/Test-BG2HD-Phase6BPackage.ps1"),
                    "-ArchivePath", str(partial)], check=True)
    print("Calcul du SHA-256 r13", flush=True)
    digest = sha(partial)
    record = dict(receipt, revision=REVISION, beta_final_local=False, area_animation_variant=VARIANT,
                  startup=STARTUP, builder="tools/prepare_beta2_r13_area_x2.py", candidate=CANDIDATE,
                  parent=dict(revision=PARENT, sha256=parent_digest), parent_archive_sha256=parent_digest,
                  installer_gui=build["visual_installer"],
                  uninstaller_gui=dict(build["visual_uninstaller"], locales=build["localization"]["locales"]),
                  fix="Core options and fonts; selector footer; separate sprite interpolation; fullscreen for new profiles",
                  qualification=dict(packaged_payload="Phase 6B, checked against retained r12 x2 splash",
                                     packaged_steam_lifecycle="pending", public_distribution="blocked",
                                     ingame_pending="First startup with fresh profile; menu and sprite choices; r12 upgrade and uninstall"))
    record["archive"] = dict(path=output.relative_to(ROOT).as_posix(), bytes=partial.stat().st_size,
                             sha256=digest, members=len(expected) + 1, content_entries=build["content_entries"])
    partial.rename(output)
    with sidecar.open("x", encoding="ascii") as stream:
        stream.write(f"{digest}  {output.name}\n")
    with record_path.open("xb") as stream:
        stream.write(json_bytes(record))
    print(f"{output.name}: {digest} ({output.stat().st_size} bytes)", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", type=Path)
    mode.add_argument("--plan", action="store_true")
    args = parser.parse_args()
    if args.verify:
        verify(args.verify)
    else:
        package(args.plan)


if __name__ == "__main__":
    main()
