"""Verify and stage the combined release delta over the pinned alpha.20 r16 base."""

import argparse
import json
from pathlib import Path
import re
import subprocess
import tempfile
import zipfile

from build_volume_candidate import (BUILD, CHECKS, COPY, DLL, MOD, RELEASE, ROOT, TP2,
                                    checksums, installed_sizes, json_bytes, require, sha_bytes)
from project_ar0606_kalah import CONFIG, INSTALLER, SELECTION as KALAH, pinned, project as project_kalah, replace_once
from project_ar1300_bridge import map_blocks, map_event_config_rules
from project_game_startup import project_game_startup
from project_patch_icons import GUI
from repack_local_candidate import verify_water_projection


STARTUP = "manifests/startup-loading-release-candidate.json"
SPCHUNKS = "manifests/spchunks-palette-release-candidate.json"
ADALON = "manifests/ar2102-exterior-release-candidate.json"
PARENT = "manifests/local-archive-alpha.20-r16.json"
SAMPLE_INI = "bg2hd/renderer/InfinityEngine-Enhancer.sample.ini"
MEDIA = "iee-assets/bridge-transition/"
SELECT = "bg2hd/tools/bg2hd-install-selection.ps1"
OPTIONS = MOD + "install-options.json"
SCENES = (
    ("ar0700_promenade", "manifests/ar0700-promenade-release-candidate.json", "CUT01.BCS", "AR0700HDPROM"),
    ("ar1607_shipwreck", "manifests/ar1607-shipwreck-release-candidate-v2.json", "CUT41R.BCS", "AR1607HDSHIP"),
    ("ar2804_basin", "manifests/ar2804-basin-release-candidate.json", "CUT55A.BCS", "B3PSND"),
)


def selection(path):
    return json.loads((RELEASE / path).read_bytes())


def add_component_rules(tp2, component, rules):
    blocks, index = map_blocks(tp2, component)
    blocks[index] = blocks[index].rstrip("\n") + "\n" + rules + "\n"
    return "".join(blocks)


def add_file(metadata, rows, component, label, group, kind, area, scale, model, item, member, destination):
    require(not any(row["destination"].lower() == destination.lower() for row in rows),
            f"Already projected: {destination}")
    require(member not in metadata, f"Duplicate archive member: {member}")
    data = metadata[member] = pinned(item)
    rows.append(dict(component_id=component, component_label=label, payload_group=group, kind=kind,
                     area=area, source=item["path"], source_run=str(Path(item["path"]).parent.as_posix()),
                     destination=destination, bytes=len(data), sha256=sha_bytes(data), qa_status="validated",
                     scale=scale, model=model, install_order=component, replaces_component_output=False))
    return f"  COPY_LARGE ~{member}~ ~{destination}~\n"


def project_event(metadata, rows, tp2, candidate, marker_script, marker):
    component, label, area = (candidate[k] for k in ("component_id", "component_label", "area"))
    qa = json.loads(pinned(candidate["qa"], text=True))
    pinned(candidate["production"], text=True)
    require(candidate["selection"] == "user-accepted" and qa["result"] == "validated",
            f"Missing validation: {area}")
    patch = candidate["game_patch"]["patch"]
    member = str(Path(patch["path"]).relative_to(RELEASE.relative_to(ROOT)).as_posix())
    metadata[member] = pinned(patch, text=True)
    witness = candidate["game_patch"]["scripts"][marker_script]["expected_vanilla_result"]
    require(marker.lower().encode() in pinned(witness).lower(), f"Missing script marker: {area}")
    require(candidate["activation"]["media_sentinel"] in
            {name.removeprefix(MEDIA) for name in candidate["media"]}, f"Missing media sentinel: {area}")
    assets = candidate.get("assets", {})
    rules = [f"  MKDIR ~{MEDIA}{area}~\n"]
    for destination, item in (candidate["media"] | assets).items():
        payload = f"bg2hd/payload/{label}/{Path(destination).name}"
        rules.append(add_file(metadata, rows, component, label, label, "map", area,
                              candidate.get("scale", 1), candidate["object"], item, payload, destination))
    rules += [f"  INCLUDE ~{member}~\n", map_event_config_rules(area)]
    event = dict(component_id=component, area=area, object=candidate["object"], config_owner="map-ar1300",
                 media_sha256={k.removeprefix(MEDIA + area + "/"): v["sha256"] for k, v in candidate["media"].items()},
                 asset_sha256={k: v["sha256"] for k, v in assets.items()},
                 script_markers={f"override/{marker_script}": marker})
    return add_component_rules(tp2, component, "".join(rules)), event


def project_adalon(read, metadata, rows, tp2, candidate):
    assets = candidate["assets"]
    proof_path = ROOT / assets["verification"]
    proof_bytes = proof_path.read_bytes().replace(b"\r\n", b"\n")
    require(sha_bytes(proof_bytes) == assets["verification_sha256_lf"], "AR2102 verification differs")
    proof = json.loads(proof_bytes)
    require(len(proof["files"]) == assets["count"] == 7, "Unexpected AR2102 page count")
    blocks, index = map_blocks(tp2, candidate["component"]["number"])
    block = blocks[index]
    bound = {dest.lower(): src for src, dest in COPY.findall(block)}
    by_dest = {row["destination"].lower(): row for row in rows if row["component_id"] == 2670}
    for name, preserved in proof["preserved"].items():
        dest = f"override/{name}".lower()
        require(sha_bytes(read(bound[dest])).lower() == preserved.lower(), f"AR2102 dependency differs: {name}")
    old_members, updated = set(), {}
    for name, patch in proof["files"].items():
        dest = f"override/{name}".lower()
        old = bound[dest]
        row = by_dest[dest]
        require(sha_bytes(read(old)).lower() == row["sha256"].lower() == patch["before"].lower(),
                f"Expected AR2102 parent page: {name}")
        source = Path(assets["source"]) / name
        data = (ROOT / source).read_bytes()
        digest = sha_bytes(data)
        require(digest.lower() == patch["after"].lower(), f"Unexpected AR2102 correction: {name}")
        member = f"{Path(old).parent.as_posix()}/{digest}.PVRZ"
        metadata[member] = data
        block = replace_once(block, f"~{old}~ ~{row['destination']}~", f"~{member}~ ~{row['destination']}~")
        row.update(source=source.as_posix(), source_run=source.parent.as_posix(), bytes=len(data), sha256=digest)
        old_members.add(old)
        updated[row["destination"]] = digest
    blocks[index] = block
    tp2 = "".join(blocks)
    referenced = {source for source, _ in COPY.findall(tp2)}
    return tp2, old_members - referenced, updated


def event_config(promenade, installer):
    source = pinned(promenade["activation"]["script"], text=True).decode("utf-8")
    source = replace_once(source, "'AR0204','AR0700'",
                          "'AR0204','AR0606','AR0700','AR1607','AR2102','AR2804'")
    source = replace_once(source, "    AR0700 = 'AR0700/smoke.alpha'",
                          "    AR0606 = 'AR0606/x2/matte.alpha'\n"
                          "    AR0700 = 'AR0700/smoke.alpha'\n"
                          "    AR1607 = 'AR1607/matte.alpha'\n"
                          "    AR2102 = 'AR2102/matte.alpha'\n"
                          "    AR2804 = 'AR2804/matte.alpha'")
    source = replace_once(source, "$expected = if ($contract.renderer.ar0700_promenade) {",
                          "$expected = if ($contract.renderer.startup_loading) {\n"
                          "        $contract.renderer.startup_loading.renderer_sha256\n"
                          "    } elseif ($contract.renderer.ar0700_promenade) {")
    require(b"Update-BG2HDLoadingComponents $setup" in installer, "Installer lacks the package upgrade path")
    return source.encode("utf-8")


def project(base, expected):
    def read(name):
        body = base.read(name)
        require(sha_bytes(body) == expected[name], f"Parent archive member differs: {name}")
        return body

    root = selection("manifests/release.json")
    linked = {KALAH, STARTUP, SPCHUNKS, ADALON, *(scene[1] for scene in SCENES)}
    scope = {key: value for key, value in root["content_scope"].items()
             if isinstance(value, str) and value in linked}
    require(linked <= set(root["manifest_files"]) and linked == set(scope.values()),
            "A release selection is missing from the root registry")
    kalah = selection(KALAH)
    metadata = project_kalah(base, kalah)
    manifests = {name: json.loads(metadata[f"{MOD}{name}.json"]) for name in (
        "content", "release", "runtime-compatibility", "renderer-bundle", "release-reconciliation",
        "optimization-release")}
    content, release, runtime, bundle, reconciliation, optimization = manifests.values()
    build = json.loads(metadata[BUILD])
    rows = content["entries"]
    renderer = runtime["renderer"]
    installer = metadata[INSTALLER] = (RELEASE / INSTALLER).read_bytes()
    tp2 = metadata[TP2].decode("utf-8")
    renderer["ar0606_kalah"]["script_markers"] = {"override/CUT86A.BCS": "BG2HDCircusTransfer"}
    for key, path, script, marker in SCENES:
        candidate = selection(path)
        tp2, renderer[key] = project_event(metadata, rows, tp2, candidate, script, marker)
    metadata[CONFIG] = event_config(selection(SCENES[0][1]), installer)
    tp2, removed, pages = project_adalon(read, metadata, rows, tp2, selection(ADALON))
    renderer["ar2102_adalon"]["asset_sha256"] = pages

    startup = selection(STARTUP)
    menu, area = startup["menu"], startup["carston"]
    for dependency in area["requires"]:
        actual, = [r for r in rows if r["destination"].lower() == dependency["install"].lower()]
        require(actual["sha256"] == dependency["sha256"], f"AR3017 archive dependency differs: {dependency['install']}")
    rules = "".join(add_file(metadata, rows, menu["component_id"], menu["component_label"], "ui-gameplay",
                             "ui", "UI", 2, "GUIBG-x2", item, item["archive"], item["install"])
                    for item in menu["atlases"])
    tp2 = add_component_rules(tp2, menu["component_id"], rules)
    grouped = area["grouped"]
    rules = add_file(metadata, rows, area["component_id"], area["component_label"], "animation-ar3017",
                     "area-animation", "AR3017", 2, "AAX4GRP1", grouped, grouped["archive"], grouped["install"])
    metadata[TP2] = add_component_rules(tp2, area["component_id"], rules).encode("utf-8")

    binary = startup["packaged_renderer"]
    dll = metadata[DLL] = pinned(binary)
    require(binary["build"]["IEE_ENABLE_PVR_LIBDEFLATE"] == "ON" and
            all(marker in dll for marker in (startup["renderer"]["map_water_build_contract"].encode(),
                b"Menu background atlas read", b"Area-animation grouped archive",
                b"AR0606 video compositing", b"AR0700 collapse returned to native terrain",
                b"AR2804 basin final video frame presented", b"SPCHUNKS")),
            "Combined renderer capabilities differ from the selected release")
    digest, size = binary["sha256"], binary["bytes"]
    inherited = kalah["renderer"]["sha256"]
    for event in renderer.values():
        if isinstance(event, dict) and event.get("renderer_sha256") == inherited:
            event["renderer_sha256"] = digest
    for key, _, _, _ in SCENES:
        renderer[key]["renderer_sha256"] = digest
    renderer["startup_loading"] = {
        "renderer_sha256": digest,
        "refresh_components": [
            {"component_id": menu["component_id"],
             "files": {item["install"]: item["sha256"] for item in menu["atlases"]}},
            {"component_id": area["component_id"], "files": {grouped["install"]: grouped["sha256"]}},
        ],
    }
    renderer["active_development_install"].update(bytes=startup["renderer"]["bytes"],
                                                    sha256=startup["renderer"]["sha256"], qa_evidence=STARTUP)
    renderer["reproducible_source_build"].update(output_bytes=size, output_sha256=digest,
                                                  build_status="Combined package renderer; Steam lifecycle pending.")
    bundle["build_environment"] = binary["build"]
    dll_entry, = [entry for entry in bundle["files"] if entry["path"] == Path(DLL).name]
    dll_entry.update(bytes=size, sha256=digest)
    effects = startup["effects"]
    runtime["owned_ini_keys"][effects["owner"]][effects["section"]][effects["key"]] = effects["value"]
    sample = read(SAMPLE_INI).decode("utf-8")
    metadata[SAMPLE_INI] = replace_once(sample, "EffectHeadCacheMiB = 256", "EffectHeadCacheMiB = 0").encode()
    sample_entry, = [entry for entry in bundle["files"] if entry["path"] == Path(SAMPLE_INI).name]
    sample_entry.update(bytes=len(metadata[SAMPLE_INI]), sha256=sha_bytes(metadata[SAMPLE_INI]))
    reconciliation["renderer"].update(sha256=digest, source=binary["path"])
    evidence = json_bytes(reconciliation)
    renderer["map_water_runtime"].update(dll_sha256=digest)
    renderer["map_water_runtime"]["evidence"].update(bytes=len(evidence), sha256=sha_bytes(evidence))
    optimization["renderer_sha256"] = digest

    for path in sorted(linked):
        if path not in release["manifest_files"]:
            release["manifest_files"].append(path)
        metadata[MOD + Path(path).name] = (RELEASE / path).read_bytes()
    release["content_scope"].update(scope)
    release["blocking_conditions"].append("post-r16-combined-steam-lifecycle-pending")
    metadata[MOD + "licenses-and-exclusions.json"] = (RELEASE / "manifests/licenses-and-exclusions.json").read_bytes()
    metadata["licenses/LIBDEFLATE-MIT.txt"] = (ROOT / "licenses/LIBDEFLATE-MIT.txt").read_bytes()
    for name, manifest in manifests.items():
        metadata[MOD + name + ".json"] = json_bytes(manifest)
    destinations, sizes = installed_sizes(rows)
    sizes_record = dict(destinations=destinations, by_kind=sizes, content_bytes=sum(sizes.values()),
                        renderer_manifest_bytes=sum(entry["bytes"] for entry in bundle["files"]))
    optimization["installed"].update(sizes_record)
    metadata[MOD + "optimization-release.json"] = json_bytes(optimization)
    build["installed_payload"].update(sizes_record)
    build.update(renderer_dll_sha256=digest, content_entries=len(rows), validated_in_game=False,
                 content_manifest_sha256=sha_bytes(metadata[MOD + "content.json"]),
                 archive_payload_files=sum(name.startswith("bg2hd/payload/")
                                           for name in (set(base.namelist()) - removed) | metadata.keys()))
    project_game_startup(base, build, metadata)
    changelog = (RELEASE / "CHANGELOG.md").read_text(encoding="utf-8")
    metadata["CHANGELOG.md"] = replace_once(changelog, "## Prochaine release · préparation",
                                             "## 0.1.0-alpha.20 — préparation après r16").encode()
    return build, metadata, removed


def compile_gui(base, metadata, workdir, *, uninstaller=False):
    selection_script, install_options = (metadata[name] if name in metadata else base.read(name)
                                         for name in (SELECT, OPTIONS))
    with tempfile.TemporaryDirectory(prefix="gui-", dir=workdir) as directory:
        inputs = Path(directory)
        installer = inputs / "Install-BG2HD.ps1"
        selector = inputs / "bg2hd-install-selection.ps1"
        options = inputs / "install-options.json"
        for path, data in ((installer, metadata[INSTALLER]), (selector, selection_script), (options, install_options)):
            path.write_bytes(data)
        command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                   str(RELEASE / "tools/Build-BG2HDGuiInstaller.ps1"), "-OutputDirectory", str(inputs),
                   "-InstallerScript", str(installer), "-SelectionScript", str(selector),
                   "-InstallOptions", str(options)]
        if uninstaller:
            command.append("-Uninstaller")
        subprocess.run(command, check=True)
        name = "Uninstall-BG2HD-GUI.exe" if uninstaller else GUI
        return (inputs / name).read_bytes()


def bind_gui(base, build, metadata, gui):
    resources = [metadata[name] if name in metadata else base.read(name) for name in (INSTALLER, SELECT, OPTIONS)]
    for data in (*resources,
                 (RELEASE / "bootstrap/BG2HD.ico").read_bytes()):
        require(data in gui, "The GUI lacks an exact installer resource")
    panorama, = (ROOT / "visuels/bannieres/sans-titre-ni-logo").glob("*-1080p-REF.png")
    png = panorama.read_bytes()
    require(png in gui, "The GUI lacks the installer panorama")
    interface_path = MOD + "interface-installation-release-candidate.json"
    interface = json.loads(metadata[interface_path] if interface_path in metadata else base.read(interface_path))
    interface["visual_installer"]["reference_banner"].update(
        source=panorama.relative_to(ROOT).as_posix(), bytes=len(png), sha256=sha_bytes(png))
    interface["visual_installer"]["catalog_sha256_lf"] = sha_bytes(resources[2].replace(b"\r\n", b"\n"))
    metadata[interface_path] = json_bytes(interface)
    metadata[GUI] = gui
    build["visual_installer"] = dict(bytes=len(gui), sha256=sha_bytes(gui))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", type=Path, help="New directory for the verified delta. Omit for a plan.")
    args = parser.parse_args()
    parent = selection(PARENT)["archive"]
    source = ROOT / parent["path"]
    require(source.stat().st_size == parent["bytes"] and
            source.with_suffix(".zip.sha256").read_text().split()[0].upper() == parent["sha256"],
            "Unexpected r16 archive")
    with zipfile.ZipFile(source) as base:
        expected = checksums(base)
        build, metadata, removed = project(base, expected)
        if args.stage:
            stage = args.stage.resolve()
            require(stage.is_relative_to(ROOT) and not stage.exists(), "Use a new staging directory in the project")
            stage.parent.mkdir(parents=True, exist_ok=True)
            gui = compile_gui(base, metadata, stage.parent)
            bind_gui(base, build, metadata, gui)
        metadata[BUILD] = json_bytes(build)
        expected = {key: value for key, value in expected.items() if key not in removed}
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
        verify_water_projection(base, metadata, expected)
        delta = {"parent_sha256": parent["sha256"], "renderer_sha256": build["renderer_dll_sha256"],
                 "projected_members": sorted(metadata), "removed_members": sorted(removed),
                 "steam_lifecycle": "pending", "gui_built": bool(args.stage)}
        if args.stage:
            metadata[CHECKS] = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items())).encode("ascii")
            stage.mkdir()
            for name, data in metadata.items():
                target = stage / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
            (stage.parent / f"{stage.name}-delta.json").write_bytes(json_bytes(delta))
        print(json_bytes(delta).decode(), end="")


if __name__ == "__main__":
    main()
