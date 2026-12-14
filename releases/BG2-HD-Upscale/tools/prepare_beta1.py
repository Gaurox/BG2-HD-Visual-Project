"""Build a full beta from the verified alpha.20 r20 archive."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from assemble_alpha20_post_r16 import assemble
from build_volume_candidate import (
    BUILD, CHECKS, DLL, MOD, RELEASE, ROOT, TP2, checksums, json_bytes, require, sha_bytes,
)
from prepare_alpha20_post_r16 import bind_gui, compile_gui
from prepare_alpha20_r19 import CANDIDATE, PLAN
from prepare_alpha20_r20 import CATALOG_MARKER, INSTALLER, INTERFACE, OPTIONS, animation_choices, lua_catalog
from project_ar0606_kalah import replace_once
from project_patch_icons import OPTIMIZATION, RUNTIME, pin, project_patch_icons


VERSION = "0.1.0-beta.1"
REVISION = "r1"
PARENT = "r20"
REPORTER = "bg2hd/options/BG2HD-BetaReport.exe"
ENDPOINT = "https://bg2hd-beta-report.gaurox.workers.dev/report"
BUILD_COMMAND = "tools/prepare_beta1.py --stage <stage> --renderer <dll> --launcher <exe> --bindings <dll> --reporter <exe>"


def project_renderer(base, build, metadata, renderer, version, revision, *, water_contract=None):
    previous = build["renderer_dll_sha256"]
    record = pin(renderer)
    digest = record["sha256"]
    runtime = json.loads(base.read(RUNTIME))
    contracts = runtime["renderer"]
    water = contracts["map_water_runtime"]
    required = ((water_contract or water["build_contract"]).encode(), b"BG2HD_MAP_TERRAIN 1", b"Area-animation grouped archive",
                b"Menu background atlas read", b"custom animations disabled by player")
    if version != VERSION:
        required += ("Bg2 HD Beta Test".encode("utf-16le"), b"BG2 HD beta badge rendered before frame presentation")
    require(renderer.startswith(b"MZ") and all(marker in renderer for marker in required),
            "The beta renderer must retain r20 capabilities and support per-area switches.")
    for contract in contracts.values():
        if isinstance(contract, dict) and contract.get("renderer_sha256") == previous:
            contract["renderer_sha256"] = digest
    contracts["reproducible_source_build"].update(
        output_sha256=digest, output_bytes=record["bytes"], build_status=f"{version}, Steam lifecycle pending.")
    contracts["custom_animation_preferences"] = {
        "section": "Shaders", "key_pattern": "EnableCustomAnimationARxxxx",
        "default": True, "applied_at": "renderer-startup",
    }

    reconciliation_path = MOD + "release-reconciliation.json"
    reconciliation = json.loads(base.read(reconciliation_path))
    reconciliation["renderer"].update(sha256=digest, source="bg2hd/renderer/InfinityEngine-Enhancer.dll")
    metadata[reconciliation_path] = json_bytes(reconciliation)
    water.update(dll_sha256=digest)
    if water_contract is not None:
        water["build_contract"] = water_contract
    water["evidence"].update(pin(metadata[reconciliation_path]))
    metadata[RUNTIME] = json_bytes(runtime)

    bundle_path = MOD + "renderer-bundle.json"
    bundle = json.loads(base.read(bundle_path))
    file, = (file for file in bundle["files"] if file["path"] == Path(DLL).name)
    require(file["sha256"] == previous, "Unexpected r20 renderer bundle.")
    file.update(record)
    before_bytes = build["installed_payload"]["renderer_manifest_bytes"]
    current_bytes = sum(item["bytes"] for item in bundle["files"])
    metadata[bundle_path] = json_bytes(bundle)
    optimization = json.loads(base.read(OPTIMIZATION))
    require(optimization["installed"]["renderer_manifest_bytes"] == before_bytes, "Renderer inventory mismatch.")
    optimization["installed"]["renderer_manifest_bytes"] = current_bytes
    optimization["renderer_sha256"] = digest
    metadata[OPTIMIZATION] = json_bytes(optimization)
    build["installed_payload"]["renderer_manifest_bytes"] = current_bytes

    plan = base.read(PLAN)
    require(json.loads(plan)["rendererHash"] == previous and plan.count(previous.encode()) == 1,
            "Unexpected map-opening renderer pin.")
    metadata[PLAN] = plan.replace(previous.encode(), digest.encode(), 1)
    opening = json.loads(base.read(CANDIDATE))
    opening["package"].update(version=version, revision=revision, renderer_sha256=digest,
                              install_plan_sha256=sha_bytes(metadata[PLAN]))
    metadata[CANDIDATE] = json_bytes(opening)
    build["renderer_dll_sha256"] = digest
    metadata[DLL] = renderer


def project_options(base, build, metadata, bindings, reporter):
    interface = json.loads(base.read(INTERFACE))
    options = interface["game_options"]
    choices = animation_choices(base, json.loads(base.read(OPTIONS)))
    for file in options["files"]:
        source = ROOT / file["source"]
        data = source.read_bytes().replace(b"\r\n", b"\n")
        file["source_sha256_lf"] = sha_bytes(data)
        if source.suffix == ".lua":
            require(data.count(CATALOG_MARKER) == 1, "The beta options are missing the animation catalog marker.")
            data = data.replace(CATALOG_MARKER, lua_catalog(choices), 1)
        if source.suffix == ".cpp":
            data = bindings
        member = file["package"]["path"]
        file["package"] = dict(path=member, **pin(data))
        metadata[member] = data
    options["custom_animation_catalog"]["mode"] = "per-map runtime preference; restart required"
    options["beta_reporting"] = {"path": REPORTER, "endpoint": ENDPOINT, **pin(reporter)}
    build["game_options"] = [file["package"] for file in options["files"]]
    build["beta_reporter"] = options["beta_reporting"]
    metadata[INTERFACE] = json_bytes(interface)
    metadata[REPORTER] = reporter


def stage_update(stage, renderer, launcher, bindings, reporter, revision=REVISION, version=VERSION):
    parent = json.loads((RELEASE / f"manifests/local-archive-alpha.20-{PARENT}.json").read_bytes())["archive"]
    require(stage.is_relative_to(ROOT) and not stage.exists(), "Use a new staging directory in the project.")
    require(all(data.startswith(b"MZ") for data in (renderer, launcher, bindings, reporter)), "Invalid beta binary.")
    stage.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(ROOT / parent["path"]) as base:
        build = json.loads(base.read(BUILD))
        open_beta = version != VERSION
        build.update(version=version, revision=revision,
                     package_kind="local-open-beta" if open_beta else "local-beta-not-public",
                     source_archive_sha256=parent["sha256"], validated_in_game=False)
        metadata = {INSTALLER: (RELEASE / INSTALLER).read_bytes()}
        project_renderer(base, build, metadata, renderer, version, revision)
        project_options(base, build, metadata, bindings, reporter)
        tp2 = base.read(TP2).decode("utf-8-sig")
        tp2 = replace_once(tp2, "VERSION ~0.1.0-alpha.20~", f"VERSION ~{version}~")
        anchor = "  COPY ~bg2hd/options/BG2HDOptions.dll~ ~BG2HDOptions.dll~"
        newline = "\r\n" if "\r\n" in tp2 else "\n"
        tp2 = replace_once(tp2, anchor, anchor + newline + f"  COPY ~{REPORTER}~ ~BG2HD-BetaReport.exe~")
        metadata[TP2] = tp2.encode()
        release_path = MOD + "release.json"
        release = json.loads(base.read(release_path))
        release["version"] = version
        release["content_scope"]["beta_feedback"] = (
            ("Open beta with anonymous report submission. " if open_beta else "Private test build. ") +
            "Report a Bug opens the Windows form with current location and copied logs.")
        metadata[release_path] = json_bytes(release)
        status = "OPEN BETA." if open_beta else "PRIVATE TEST BUILD."
        metadata["BUILD-STATUS.txt"] = f"BG2 HD Visual Project {version} {revision}\n{status} Steam lifecycle pending.\n".encode()
        metadata["BETA-TEST.txt"] = (RELEASE / "docs/BETA-TEST.txt").read_bytes()
        header, history = base.read("CHANGELOG.md").decode("utf-8-sig").split("\n", 1)
        metadata["CHANGELOG.md"] = (
            header + f"\n\n## {version} {revision}\n\n"
            "- Bandeau bêta dans le jeu, formulaire Windows et rapport avec zone et journaux.\n"
            "- Cases par carte pour les animations personnalisées déjà installées.\n\n"
            + history.lstrip("\n")).encode()
        gui = compile_gui(base, metadata, stage.parent)
        project_patch_icons(base, build, metadata, launcher, gui, include_icon_file=False)
        runtime = json.loads(metadata[RUNTIME])
        runtime["beta_reporter"] = {
            "core_files": {
                "Baldur.exe": sha_bytes(launcher),
                "InfinityEngine-Enhancer.dll": sha_bytes(renderer),
                "BG2HD-BetaReport.exe": sha_bytes(reporter),
                "BG2HDOptions.dll": sha_bytes(bindings),
                "override/M_BG2HDO.lua": sha_bytes(metadata["bg2hd/options/M_BG2HDO.lua"]),
                "override/BG2HDOPT.menu": sha_bytes(metadata["bg2hd/options/BG2HDOPT.menu"]),
            },
        }
        metadata[RUNTIME] = json_bytes(runtime)
        bind_gui(base, build, metadata, gui)
        metadata[BUILD] = json_bytes(build)
        expected = checksums(base)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})

    delta = {"parent_sha256": parent["sha256"], "renderer_sha256": build["renderer_dll_sha256"],
             "projected_members": sorted(metadata), "removed_members": [], "steam_lifecycle": "pending"}
    metadata[CHECKS] = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items())).encode("ascii")
    stage.mkdir()
    for name, data in metadata.items():
        target = stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    stage.with_name(stage.name + "-delta.json").write_bytes(json_bytes(delta))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--version", default=VERSION, choices=(VERSION, "0.1.0-beta.2"))
    parser.add_argument("--revision", default=REVISION, choices=("r1", "r2"))
    for name in ("renderer", "launcher", "bindings", "reporter"):
        parser.add_argument("--" + name, type=Path)
    parser.add_argument("--package", action="store_true")
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    if args.package:
        assemble(args.stage.resolve(), args.resume, revision=args.revision, parent_revision=PARENT, version=args.version,
                 receipt_name=f"local-archive-{args.version.removeprefix('0.1.0-')}-{args.revision}.json",
                 builder=BUILD_COMMAND + f" --version {args.version} --revision {args.revision}")
    else:
        binaries = (args.renderer, args.launcher, args.bindings, args.reporter)
        if not all(binaries):
            parser.error("--renderer, --launcher, --bindings and --reporter are required for staging")
        stage_update(args.stage.resolve(), *(path.read_bytes() for path in binaries),
                     revision=args.revision, version=args.version)


if __name__ == "__main__":
    main()
