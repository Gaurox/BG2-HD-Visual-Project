"""Split the four new map events into selectable components and package alpha.20 r18."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from assemble_alpha20_post_r16 import assemble
from build_volume_candidate import BUILD, CHECKS, COPY, MOD, RELEASE, ROOT, TP2, checksums, json_bytes, require, sha_bytes
from prepare_alpha20_post_r16 import INSTALLER, OPTIONS, SELECT, bind_gui, compile_gui
from project_ar1300_bridge import map_blocks


PARENT = "r17"
REVISION = "r18"
SCENES = (
    ("ar0606_kalah", 6100, "Fin de l’illusion de Kalah", "Kalah's illusion"),
    ("ar0700_promenade", 6110, "Effondrement de la Promenade", "Promenade collapse"),
    ("ar1607_shipwreck", 6120, "Naufrage de Saemon", "Saemon's shipwreck"),
    ("ar2804_basin", 6130, "Vidange du bassin de Suldanessellar", "Suldanessellar basin"),
)


def legacy_scene_requirement(map_id, area):
    inventory = f"bg2hd/backup/{map_id}/UNINSTALL.{map_id}"
    prefix = f"iee-assets/bridge-transition/{area}/"
    return (f"  REQUIRE_PREDICATE (NOT FILE_EXISTS ~{inventory}~ OR NOT FILE_CONTAINS ~{inventory}~ ~{prefix}~) "
            "~Run the BG2 HD installer to migrate the animation from the installed HD map.~\n")


def split_scenes(tp2, components, content, renderer):
    new_blocks = []
    for key, component_id, title, weidu_title in SCENES:
        event = renderer[key]
        map_id = event["component_id"]
        area = event["area"]
        label = f"custom-animation-{area.lower()}"
        blocks, index = map_blocks(tp2, map_id)
        prefix = f"iee-assets/bridge-transition/{area}/"
        marker = f"  MKDIR ~{prefix.rstrip('/')}"
        require(blocks[index].count(marker) == 1, f"Could not isolate the animation for {area}")
        map_block, animation = blocks[index].split(marker)
        animation = marker + animation
        destinations = {destination.casefold() for _, destination in COPY.findall(animation)}
        expected = {f"{prefix}{media}".casefold() for media in event["media_sha256"]}
        expected.update(asset.casefold() for asset in event["asset_sha256"])
        require(destinations == expected, f"Animation copies differ from the runtime contract for {area}")
        require(not any(destination.casefold() in destinations for _, destination in COPY.findall(map_block)),
                f"The map would still own animation files for {area}")
        blocks[index] = map_block.rstrip() + "\n\n"
        tp2 = "".join(blocks)
        new_blocks.append(
            f"BEGIN ~Custom animation - {weidu_title} ({area})~\n"
            f"  DESIGNATED {component_id}\n  LABEL ~{label}~\n"
            "  REQUIRE_PREDICATE GAME_IS ~bg2ee~ @11\n"
            f"  REQUIRE_COMPONENT ~bg2hd/bg2hd.tp2~ ~{map_id}~ @15\n"
            + legacy_scene_requirement(map_id, area)
            + animation.rstrip() + "\n"
        )
        rows = [row for row in content if row["component_id"] == map_id and
                row["destination"].casefold() in destinations]
        require(len(rows) == len(destinations) and {row["destination"].casefold() for row in rows} == destinations,
                f"Incomplete content manifest for {area}")
        require(not any(component["id"] == component_id or component["label"] == label for component in components),
                f"Component collision: {label}")
        components.append(dict(id=component_id, label=label, name=f"{title} ({area})",
                               status="validated", depends_on=[map_id],
                               payload_groups=sorted({row["payload_group"] for row in rows})))
        for row in rows:
            row.update(component_id=component_id, component_label=label, install_order=component_id)
        event.update(component_id=component_id, legacy_map_component_id=map_id)
    return tp2.rstrip() + "\n\n" + "\n".join(new_blocks)


def stage_update(stage):
    path = RELEASE / f"manifests/local-archive-alpha.20-{PARENT}.json"
    parent = json.loads(path.read_bytes())["archive"]
    source = ROOT / parent["path"]
    require(stage.is_relative_to(ROOT) and not stage.exists(), "Use a new staging directory in the project")
    stage.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(source) as base:
        def manifest(name):
            return json.loads(base.read(MOD + name + ".json"))

        content = manifest("content")
        runtime = manifest("runtime-compatibility")
        components = manifest("components")
        build = json.loads(base.read(BUILD))
        tp2 = base.read(TP2).decode("utf-8-sig").replace("\r\n", "\n")
        tp2 = split_scenes(tp2, components["components"], content["entries"], runtime["renderer"])
        release = manifest("release")
        release["content_scope"]["custom_animation_install_components"] = [scene[1] for scene in SCENES]
        catalog = (RELEASE / "manifests/install-options.json").read_bytes()
        changelog = base.read("CHANGELOG.md").decode("utf-8")
        heading, previous = changelog.split("\n", 1)
        changelog = (heading + "\n\n## 0.1.0-alpha.20 r18\n\n"
                     "- Ajoute les quatre scènes récentes à la famille **Animations personnalisées**. "
                     "Chaque scène installe sa carte HD requise.\n"
                     "- Affiche la progression de l’installation avec une jauge fine et un pourcentage.\n\n"
                     + previous.lstrip("\n"))
        metadata = {
            TP2: tp2.encode(),
            OPTIONS: catalog,
            INSTALLER: (RELEASE / INSTALLER).read_bytes(),
            SELECT: (RELEASE / SELECT).read_bytes(),
            "CHANGELOG.md": changelog.encode(),
        }
        for name, value in (("content", content), ("runtime-compatibility", runtime),
                            ("components", components), ("release", release)):
            metadata[MOD + name + ".json"] = json_bytes(value)
        build.update(source_archive_sha256=parent["sha256"],
                     content_manifest_sha256=sha_bytes(metadata[MOD + "content.json"]),
                     installer_choices={"options": len(json.loads(catalog)["options"]), "sha256": sha_bytes(catalog)})
        gui = compile_gui(base, metadata, stage.parent)
        bind_gui(base, build, metadata, gui)
        metadata[BUILD] = json_bytes(build)
        expected = checksums(base)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})

    delta = {"parent_sha256": parent["sha256"], "renderer_sha256": build["renderer_dll_sha256"],
             "projected_members": sorted(metadata), "removed_members": [],
             "steam_lifecycle": "pending", "gui_built": True}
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
    parser.add_argument("--package", action="store_true", help="Assemble a previously prepared and checked stage.")
    args = parser.parse_args()
    stage = args.stage.resolve()
    if args.package:
        assemble(stage, revision=REVISION, parent_revision=PARENT,
                 builder="tools/prepare_alpha20_r18.py --stage <stage> [--package]")
    else:
        stage_update(stage)
