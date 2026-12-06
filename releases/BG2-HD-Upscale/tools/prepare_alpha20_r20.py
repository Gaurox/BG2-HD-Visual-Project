"""Include the per-map custom-animation catalog in the installer and the in-game menu."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from assemble_alpha20_post_r16 import VERSION, assemble
from build_volume_candidate import BUILD, CHECKS, MOD, RELEASE, ROOT, checksums, json_bytes, require, sha_bytes
from prepare_alpha20_post_r16 import INSTALLER, OPTIONS, SELECT, bind_gui, compile_gui
from project_patch_icons import RUNTIME, project_patch_icons


PARENT = "r19"
REVISION = "r20"
INTERFACE = MOD + "interface-installation-release-candidate.json"
CATALOG_MARKER = b"local customAnimations = {} -- @BG2HD_CUSTOM_ANIMATIONS@"


def animation_choices(base, catalog):
    option, = (option for option in catalog["options"] if option["key"] == "custom-animations")
    choices = option["choices"]
    areas = {event["area"] for event in json.loads(
        (ROOT / "maps/custom-animations/index.json").read_bytes())["events"]}
    renderer = json.loads(base.read(MOD + "runtime-compatibility.json"))["renderer"]
    expected = {event["area"]: event["component_id"] for event in renderer.values()
                if isinstance(event, dict) and event.get("area") in areas and "component_id" in event}
    components = {component["id"] for component in json.loads(base.read(MOD + "components.json"))["components"]}
    require(len(choices) == len(areas) and {choice["area"] for choice in choices} == areas == expected.keys(),
            "The animation menu must contain one entry per indexed map")
    for choice in choices:
        require(choice["component"] == expected[choice["area"]] and choice["component"] in components,
                f"The menu does not select the packaged event for {choice['area']}")
    return choices


def lua_catalog(choices):
    rows = []
    for item in choices:
        area = json.dumps(item["area"])
        name = json.dumps(item["name_en"], ensure_ascii=False)
        rows.append(f"    {{ area = {area}, component = {item['component']}, name = {name} }},")
    return ("local customAnimations = {\n" + "\n".join(rows) + "\n}").encode()


def project(base, parent_sha):
    build = json.loads(base.read(BUILD))
    interface = json.loads(base.read(INTERFACE))
    catalog = (RELEASE / "manifests/install-options.json").read_bytes()
    options = json.loads(catalog)
    choices = animation_choices(base, options)
    metadata = {OPTIONS: catalog, SELECT: (RELEASE / SELECT).read_bytes(), INSTALLER: (RELEASE / INSTALLER).read_bytes()}
    for file in interface["game_options"]["files"]:
        source = ROOT / file["source"]
        member = file["package"]["path"]
        if source.suffix not in (".lua", ".menu"):
            continue
        data = source.read_bytes().replace(b"\r\n", b"\n")
        file["source_sha256_lf"] = sha_bytes(data)
        if source.suffix == ".lua":
            require(data.count(CATALOG_MARKER) == 1, "The in-game menu is missing its single catalog marker")
            data = data.replace(CATALOG_MARKER, lua_catalog(choices), 1)
        metadata[member] = data
        file["package"] = dict(path=member, bytes=len(data), sha256=sha_bytes(data))
    interface["game_options"]["custom_animation_catalog"] = {
        "path": OPTIONS, "key": "custom-animations", "maps": len(choices), "mode": "read-only"
    }
    metadata[INTERFACE] = json_bytes(interface)
    build.update(revision=REVISION, source_archive_sha256=parent_sha, validated_in_game=False,
                 game_options=[file["package"] for file in interface["game_options"]["files"]],
                 installer_choices={"options": len(options["options"]), "sha256": sha_bytes(catalog)})

    changelog = base.read("CHANGELOG.md").decode("utf-8-sig")
    heading, previous = changelog.split("\n", 1)
    changelog = (
        heading + f"\n\n## {VERSION} {REVISION}\n\n"
        "- Affiche une case par carte concernée dans **Animations personnalisées**, avec la description "
        "des scènes et une sélection synchronisée avec **Cartes HD** pour les composants communs.\n"
        "- Affiche les mêmes groupes et leur état d’installation dans **BG2 HD Options** en jeu, "
        "ainsi que l’état de l’ouverture rapide de la carte.\n"
        "- Conserve le raccourci Steam, intègre l’icône BG2 HD au lanceur et à l’installeur "
        "et applique l’icône officielle à la fenêtre du jeu.\n\n" + previous.lstrip("\n")
    )
    metadata["CHANGELOG.md"] = changelog.encode()
    return build, metadata


def stage_update(stage, launcher):
    parent = json.loads((RELEASE / f"manifests/local-archive-alpha.20-{PARENT}.json").read_bytes())["archive"]
    require(stage.is_relative_to(ROOT) and not stage.exists(), "Use a new staging directory in the project")
    stage.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(ROOT / parent["path"]) as base:
        build, metadata = project(base, parent["sha256"])
        gui = compile_gui(base, metadata, stage.parent)
        project_patch_icons(base, build, metadata, launcher.read_bytes(), gui, include_icon_file=False)
        runtime = json.loads(metadata[RUNTIME])
        contract = runtime["steam_launch_contract"]
        contract.pop("desktop_shortcut_target", None)
        contract.update(desktop_shortcut="preserve the existing Steam shortcut", game_window_icon="BaldurReal.exe")
        metadata[RUNTIME] = json_bytes(runtime)
        metadata["docs/STEAM_INTEGRATION.md"] = (RELEASE / "docs/STEAM_INTEGRATION.md").read_bytes()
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


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--launcher", type=Path, help="Compiled BG2HD-Splash.exe for this stage.")
    parser.add_argument("--output-directory", type=Path, help="Stage the checked ZIP, checksum and receipt outside dist-local.")
    parser.add_argument("--package", action="store_true", help="Assemble a previously prepared and checked stage.")
    args = parser.parse_args()
    stage = args.stage.resolve()
    if args.package:
        assemble(stage, revision=REVISION, parent_revision=PARENT,
                 output_directory=args.output_directory,
                 builder="tools/prepare_alpha20_r20.py --stage <stage> --launcher <exe> [--package --output-directory <dir>]")
    else:
        if args.launcher is None:
            parser.error("--launcher is required to prepare the stage")
        stage_update(stage, args.launcher)
