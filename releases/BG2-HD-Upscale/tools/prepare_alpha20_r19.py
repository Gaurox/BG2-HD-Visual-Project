"""Prepare the corrected map-opening component and installer for alpha.20 r19."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from assemble_alpha20_post_r16 import VERSION, assemble
from build_volume_candidate import BUILD, CHECKS, DLL, MOD, RELEASE, ROOT, TP2, checksums, json_bytes, require, sha_bytes
from prepare_alpha20_post_r16 import INSTALLER, bind_gui, compile_gui
from prepare_alpha20_r18 import SCENES, legacy_scene_requirement
from project_ar0606_kalah import replace_once


PARENT = "r18"
REVISION = "r19"
PLAN = MOD + "map-opening-install.json"
CANDIDATE = MOD + "map-opening-release-candidate.json"


def project(base, parent_sha):
    build = json.loads(base.read(BUILD))
    bundle = json.loads(base.read(MOD + "renderer-bundle.json"))
    renderer = base.read(DLL)
    digest = sha_bytes(renderer)
    dll_record, = (record for record in bundle["files"] if record["path"] == Path(DLL).name)
    require(digest == dll_record["sha256"] == build["renderer_dll_sha256"],
            "The shipped renderer differs from the build manifests")
    require(b"IEE-map-terrain.index" in renderer and b"BG2HD_MAP_TERRAIN 1" in renderer,
            "The shipped renderer does not support the local-map plan")

    previous_plan = base.read(PLAN)
    plan = json.loads(previous_plan)
    candidate = json.loads(base.read(CANDIDATE))
    package_contract = candidate["package"]
    require(plan["version"] == 1 and len(plan["variants"]) == build["map_opening"]["variants"] and
            package_contract["component"] == build["map_opening"]["component"] == 6000,
            "Unexpected local-map contract")
    previous_digest = plan["rendererHash"].encode("ascii")
    require(previous_plan.count(previous_digest) == 1, "The renderer pin must occur exactly once in the plan")
    corrected_plan = previous_plan.replace(previous_digest, digest.encode("ascii"), 1)
    package_contract.update(version=VERSION, revision=REVISION, renderer_sha256=digest,
                            install_plan_sha256=sha_bytes(corrected_plan))
    build.update(revision=REVISION, source_archive_sha256=parent_sha, validated_in_game=False)

    runtime = json.loads(base.read(MOD + "runtime-compatibility.json"))
    tp2 = base.read(TP2).decode("utf-8-sig").replace("\r\n", "\n")
    for key, _, _, _ in SCENES:
        event = runtime["renderer"][key]
        map_id, area = event["legacy_map_component_id"], event["area"]
        inventory = f"bg2hd/backup/{map_id}/UNINSTALL.{map_id}"
        old = (f"  REQUIRE_PREDICATE NOT FILE_CONTAINS ~{inventory}~ ~iee-assets/bridge-transition/{area}/~ "
               "~Run the BG2 HD installer to migrate the animation from the installed HD map.~\n")
        tp2 = replace_once(tp2, old, legacy_scene_requirement(map_id, area))

    changelog = base.read("CHANGELOG.md").decode("utf-8-sig")
    heading, previous = changelog.split("\n", 1)
    changelog = (heading + f"\n\n## {VERSION} {REVISION}\n\n"
                 "- Corrige l’échec du composant 6000 en liant le plan d’ouverture rapide "
                 "de la carte locale au moteur livré par l’installateur.\n"
                 "- Corrige la sélection partielle quand une carte associée à une animation est absente.\n"
                 "- Affiche **BG2 HD installé** et **Fermer** après réussite ou à la réouverture d’une "
                 "installation complète. Une installation partielle affiche son nombre de composants.\n\n"
                 + previous.lstrip("\n"))
    return build, {
        TP2: tp2.encode(),
        INSTALLER: (RELEASE / INSTALLER).read_bytes(),
        PLAN: corrected_plan,
        CANDIDATE: json_bytes(candidate),
        "CHANGELOG.md": changelog.encode(),
    }, digest


def stage_update(stage):
    parent = json.loads((RELEASE / f"manifests/local-archive-alpha.20-{PARENT}.json").read_bytes())["archive"]
    require(stage.is_relative_to(ROOT) and not stage.exists(), "Use a new staging directory in the project")
    stage.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(ROOT / parent["path"]) as base:
        build, metadata, renderer_hash = project(base, parent["sha256"])
        gui = compile_gui(base, metadata, stage.parent)
        bind_gui(base, build, metadata, gui)
        metadata[BUILD] = json_bytes(build)
        expected = checksums(base)
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})

    delta = {"parent_sha256": parent["sha256"], "renderer_sha256": renderer_hash,
             "projected_members": sorted(metadata), "removed_members": [], "steam_lifecycle": "pending"}
    metadata[CHECKS] = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items())).encode("ascii")
    stage.mkdir(parents=True)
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
                 builder="tools/prepare_alpha20_r19.py --stage <stage> [--package]")
    else:
        stage_update(stage)
