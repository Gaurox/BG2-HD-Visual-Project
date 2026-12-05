"""Stage the validated Kalah event over alpha.20 r16 for the next local package."""

import argparse
import json
from pathlib import Path
import zipfile

from build_volume_candidate import BUILD, CHECKS, COPY, MOD, RELEASE, ROOT, TP2, checksums, installed_sizes, json_bytes, require, sha_bytes
from project_ar1300_bridge import map_blocks, map_event_config_rules

SELECTION = "manifests/ar0606-kalah-release-candidate-v2.json"
SCOPE = "required_ar0606_kalah_candidate"
COMPONENT = 2180
OWNER = "map-ar0606"
MEDIA = "iee-assets/bridge-transition/AR0606/"
MEDIA_X2 = MEDIA + "x2/"
DLL = "bg2hd/renderer/InfinityEngine-Enhancer.dll"
PATCH = "bg2hd/tools/ar0606-kalah-x2.tph"
CONFIG = "bg2hd/tools/bg2hd-map-events.ps1"
INSTALLER = "bg2hd/tools/Install-BG2HD.ps1"
GUI = "Install-BG2HD-GUI.exe"


def pinned(record, text=False):
    data = (ROOT / record["path"]).read_bytes()
    if text:
        data = data.replace(b"\r\n", b"\n")
    require((len(data), sha_bytes(data)) == (record["bytes"], record["sha256"]),
            f"Prepared input differs: {record['path']}")
    return data


def replace_once(text, old, new):
    require(text.count(old) == 1, f"Unexpected r16 anchor: {old}")
    return text.replace(old, new, 1)


def config_script(data):
    text = data.decode("utf-8").replace("\r\n", "\n")
    text = replace_once(text, "'AR0204','AR1300'", "'AR0204','AR0606','AR1300'")
    text = replace_once(text, "    AR1300 = ", "    AR0606 = 'AR0606/x2/matte.alpha'\n    AR1300 = ")
    return replace_once(text,
        "$expected = if ($contract.renderer.ar2900_eyes) {",
        "$expected = if ($contract.renderer.ar0606_kalah) {\n"
        "        $contract.renderer.ar0606_kalah.renderer_sha256\n"
        "    } elseif ($contract.renderer.ar2900_eyes) {").encode("utf-8")


def installer_script(data):
    text = data.decode("utf-8").replace("\r\n", "\n")
    text = replace_once(text, "        Update-BG2HDMapEvent $setup 'ar2102_adalon'",
        "        Update-BG2HDMapEvent $setup 'ar0606_kalah' 'transition de la tente de Kalah' 'override/CUT86A.BCS'\n"
        "        Update-BG2HDMapEvent $setup 'ar2102_adalon'")
    text = replace_once(text, "    if (-not $RequiredFile) { return $true }", """    if ($Event.PSObject.Properties['asset_sha256']) {
        foreach ($asset in $Event.asset_sha256.PSObject.Properties) {
            $path = Join-Path $game $asset.Name
            if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or (Get-Hash $path) -ne $asset.Value) {
                return $false
            }
        }
        foreach ($name in $Event.required_scripts) {
            if (-not (Test-Path -LiteralPath (Join-Path $game $name) -PathType Leaf)) { return $false }
        }
    }
    if (-not $RequiredFile) { return $true }""")
    return replace_once(text, "    if ($Event.PSObject.Properties['stock_patch_sha256']) {",
        "    if ($Event.PSObject.Properties['script_marker']) {\n"
        "        return [IO.File]::ReadAllText($script).Contains($Event.script_marker)\n"
        "    }\n"
        "    if ($Event.PSObject.Properties['stock_patch_sha256']) {").encode("utf-8")


def project(base, candidate, gui=None):
    original = checksums(base)

    def read(name):
        data = base.read(name)
        require(sha_bytes(data) == original[name], f"Parent data differs: {name}")
        return data

    qa = json.loads(pinned(candidate["qa"], text=True))
    production = json.loads(pinned(candidate["production"], text=True))
    digest = candidate["renderer"]["sha256"]
    require(qa["result"] == "validated" and qa["size"] == candidate["size"] == [1920, 1280] and
            qa["video_sha256"] == candidate["media"][MEDIA_X2 + "open.mp4"]["sha256"] and
            production["renderer"] == candidate["renderer"] and candidate["component_id"] == COMPONENT and
            candidate["component_label"] == OWNER, "The circus selection differs from QA")

    manifests = {name: json.loads(read(f"{MOD}{name}.json")) for name in (
        "content", "release", "runtime-compatibility", "renderer-bundle",
        "release-reconciliation", "optimization-release")}
    content, release, runtime, bundle, reconciliation, optimization = manifests.values()
    contract = runtime["renderer"]
    water = contract["map_water_runtime"]
    renderer, = (row for row in bundle["files"] if row["path"] == Path(DLL).name)
    dll = pinned(candidate["renderer"])
    old = candidate["parent_renderer_sha256"]
    require(old == original[DLL] == renderer["sha256"] == water["dll_sha256"] and
            water["build_contract"].encode("ascii") in dll and b"BG2EE 2.7.3.x" in dll,
            "The validated renderer and parent map contracts differ")
    require(runtime["owned_ini_keys"]["map-ar1300"]["Shaders"]["EnableBridgeTransitionPreview"] == "true",
            "The shared map-event activation is missing")
    metadata = {DLL: dll, PATCH: pinned(candidate["game_patch"]["patch"], text=True),
                CONFIG: config_script(read(CONFIG)), INSTALLER: installer_script(read(INSTALLER))}
    script = read(TP2).decode("utf-8-sig").replace("\r\n", "\n")
    blocks, index = map_blocks(script, COMPONENT)
    destinations = {row["destination"].lower() for row in content["entries"]}
    entries = candidate["media"] | candidate["assets"]
    require(set(candidate["media"]) == {MEDIA_X2 + name for name in ("open.mp4", "open.bgra", "closed.bgra", "matte.alpha")} and
            set(candidate["assets"]) == {"override/B3KALH.lua", "override/B3KVEIL.bam", "override/B3KVLOOP.vvc",
                                         "override/B3KVDISS.vvc", "override/B3KFX2.WAV"},
            "Unexpected circus payload")
    rules = [f"  MKDIR ~{MEDIA_X2.rstrip('/')}~"]
    for destination, record in entries.items():
        require(destination.lower() not in destinations and production["files"][destination] == record,
                f"Duplicate or unapproved circus input: {destination}")
        member = f"bg2hd/payload/{OWNER}/{Path(destination).name}"
        metadata[member] = pinned(record)
        rules.append(f"  COPY_LARGE ~{member}~ ~{destination}~")
        content["entries"].append(dict(
            component_id=COMPONENT, component_label=OWNER, payload_group=OWNER,
            kind="map", area="AR0606", source=record["path"], source_run=candidate["production"]["path"],
            destination=destination, bytes=record["bytes"], sha256=record["sha256"],
            qa_status="validated", scale=candidate["scale"], model="Kalah-v14", install_order=COMPONENT,
            replaces_component_output=False))
    rules.append(f"  INCLUDE ~{PATCH}~")
    blocks[index] = blocks[index].rstrip("\n") + "\n" + "\n".join(rules) + "\n" + map_event_config_rules("AR0606") + "\n"
    metadata[TP2] = "".join(blocks).encode("utf-8")
    require(dict(COPY.findall(blocks[index])).keys() >=
            {f"bg2hd/payload/{OWNER}/{Path(path).name}" for path in entries}, "Incomplete map component")
    for event in contract.values():
        if isinstance(event, dict) and event.get("renderer_sha256") == old:
            event["renderer_sha256"] = digest
    contract["ar0606_kalah"] = dict(
        component_id=COMPONENT, area="AR0606", object="CUT86A", config_owner="map-ar1300",
        renderer_sha256=digest, script_marker="BG2HDCircusTransfer()",
        required_scripts=["override/CUT86A.BCS", "override/AR0607.BCS"],
        asset_sha256={key: record["sha256"] for key, record in candidate["assets"].items()},
        media_sha256={key.removeprefix(MEDIA): record["sha256"] for key, record in candidate["media"].items()})
    renderer.update(bytes=len(dll), sha256=digest)
    contract["active_development_install"].update(bytes=len(dll), sha256=digest,
                                                  qa_evidence=candidate["production"]["path"])
    contract["reproducible_source_build"].update(output_bytes=len(dll), output_sha256=digest,
                                                  build_status="Kalah v14 x2 validated in Steam dev.")
    reconciliation["renderer"].update(sha256=digest, source=candidate["renderer"]["path"])
    evidence = json_bytes(reconciliation)
    water["dll_sha256"] = digest
    water["evidence"].update(bytes=len(evidence), sha256=sha_bytes(evidence))
    release["manifest_files"].append(SELECTION)
    release["content_scope"][SCOPE] = SELECTION
    release["blocking_conditions"].append("ar0606-kalah-packaged-steam-lifecycle-pending")
    metadata[MOD + Path(SELECTION).name] = json_bytes(candidate)

    count, sizes = installed_sizes(content["entries"])
    installed = dict(destinations=count, by_kind=sizes, content_bytes=sum(sizes.values()),
                     renderer_manifest_bytes=sum(row["bytes"] for row in bundle["files"]))
    optimization["installed"].update(installed)
    optimization["renderer_sha256"] = digest
    for name, manifest in manifests.items():
        metadata[f"{MOD}{name}.json"] = json_bytes(manifest)

    build = json.loads(read(BUILD))
    build["installed_payload"].update(installed)
    build.update(renderer_dll_sha256=digest, content_entries=len(content["entries"]), validated_in_game=False,
                 source_archive_sha256=candidate["parent_archive"]["sha256"],
                 content_manifest_sha256=sha_bytes(metadata[f"{MOD}content.json"]),
                 archive_payload_files=sum(name.startswith("bg2hd/payload/") for name in set(base.namelist()) | metadata.keys()))
    if gui:
        data = Path(gui).read_bytes()
        require(all(resource in data for resource in
                    (metadata[INSTALLER], read(MOD + "install-options.json"),
                     read("bg2hd/tools/bg2hd-install-selection.ps1"))), "GUI embeds different installer inputs")
        metadata[GUI] = data
        build["visual_installer"] = dict(bytes=len(data), sha256=sha_bytes(data))
    metadata[BUILD] = json_bytes(build)
    changelog = read("CHANGELOG.md").decode("utf-8").replace("\r\n", "\n")
    heading = f"## {build['version']} — candidat local\n\n"
    metadata["CHANGELOG.md"] = replace_once(changelog, heading, heading +
        "- Anime la fin de l’illusion de Kalah, avec raccord du groupe et dissipation sur place des illusions.\n").encode("utf-8")
    return metadata


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, type=Path)
    args = parser.parse_args()
    candidate = json.loads((RELEASE / SELECTION).read_bytes())
    parent = candidate["parent_archive"]
    source = ROOT / parent["path"]
    require(source.stat().st_size == parent["bytes"] and
            source.with_suffix(".zip.sha256").read_text().split()[0].upper() == parent["sha256"],
            "The parent archive receipt differs")
    gui = candidate["installer_gui"]
    pinned(gui)
    with zipfile.ZipFile(source) as base:
        changes = project(base, candidate, ROOT / gui["path"])
        expected = checksums(base)
    expected.update({name: sha_bytes(data) for name, data in changes.items()})
    changes[CHECKS] = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items())).encode("ascii")
    args.stage.mkdir(parents=True, exist_ok=False)
    for name, data in changes.items():
        target = args.stage / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    print(f"{len(changes)} members staged with verified GUI: {args.stage}")


if __name__ == "__main__":
    main()
