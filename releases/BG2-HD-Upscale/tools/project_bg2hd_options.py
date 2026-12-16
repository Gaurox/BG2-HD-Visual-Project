"""Project the prepared BG2 HD interface delta without assembling the release ZIP."""

import argparse
import json
from pathlib import Path
from zipfile import ZipFile

from build_volume_candidate import BUILD, RELEASE, ROOT, json_bytes, require, sha_bytes
from prepare_alpha20_post_r16 import INSTALLER, bind_gui, compile_gui
from prepare_beta_localization import INTERFACE, LUA, MENU, MESSAGES, project_options, read_catalog
from project_patch_icons import pin


CANDIDATE = "manifests/bg2hd-options-20261216-release-candidate.json"
UNINSTALL_GUI = "Uninstall-BG2HD-GUI.exe"


def project(parent, build, metadata, workdir):
    candidate = json.loads((RELEASE / CANDIDATE).read_bytes())
    inputs = {}
    for row in candidate["inputs"]:
        data = (ROOT / row["source"]).read_bytes()
        require(sha_bytes(data.replace(b"\r\n", b"\n")) == row["sha256_lf"],
                f"Options source differs: {row['source']}")
        inputs[row["member"]] = (row["source"], data)

    parent_files = {row["package"]["path"]: row for row in
                    json.loads(parent.read(INTERFACE))["game_options"]["files"]}
    for member in (LUA, MENU):
        require(parent_files[member]["source"] == inputs[member][0], f"Unexpected source: {member}")

    catalog = inputs[MESSAGES][1]
    catalogs = read_catalog(catalog)
    require(list(catalogs) == list(read_catalog(parent.read(MESSAGES))), "Locale order changed")
    metadata[MESSAGES] = catalog
    project_options(parent, build, metadata, catalogs)
    for member in (LUA, MENU):
        require(member in metadata, f"Missing projected menu file: {member}")

    gui_inputs = {INSTALLER: parent.read(INSTALLER), **metadata}
    gui = compile_gui(parent, gui_inputs, workdir)
    uninstaller = compile_gui(parent, gui_inputs, workdir, uninstaller=True)
    require(catalog in gui and catalog in uninstaller, "GUI localization catalog differs")
    bind_gui(parent, build, metadata, gui)
    metadata[UNINSTALL_GUI] = uninstaller
    build["uninstaller_gui"] = dict(**pin(uninstaller), locales=list(catalogs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    metadata = {}
    with ZipFile(args.base) as parent:
        build = json.loads(parent.read(BUILD))
        project(parent, build, metadata, args.output)
    metadata[BUILD] = json_bytes(build)
    for member, data in metadata.items():
        target = args.output / member
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"{len(metadata)} membres projetés sous {args.output}")


if __name__ == "__main__":
    main()
