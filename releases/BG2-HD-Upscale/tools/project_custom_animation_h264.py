"""Project the selected H.264 map event media over local alpha.20 r15."""

import argparse
import json
from pathlib import Path
import subprocess
import zipfile

from build_volume_candidate import (
    BUILD, CHECKS, COPY, MOD, RELEASE, ROOT, TP2, ZIP_EPOCH,
    checksums, installed_sizes, json_bytes, require, sha, sha_bytes, transfer_entry,
)
from project_ar1300_bridge import map_event_config_rules

CANDIDATE = "manifests/custom-animation-h264-release-candidate.json"
CANDIDATE_V2 = "manifests/custom-animation-h264-release-candidate-v2.json"
SCOPE = "required_custom_animation_h264_candidate"
MEDIA = "iee-assets/bridge-transition/"
DLL_NAME = "InfinityEngine-Enhancer.dll"
DLL = "bg2hd/renderer/" + DLL_NAME
INSTALLER = "bg2hd/tools/Install-BG2HD.ps1"
GUI = "Install-BG2HD-GUI.exe"
LEGACY_VINE = MEDIA + "AR2806/open.mp4"
VINE2 = MEDIA + "AR2806/VINE2/"
SHARED_CONFIG = "bg2hd/tools/bg2hd-map-events.ps1"
ADALON_PATCH = "bg2hd/tools/ar2102-adalon.tph"
ADALON_COMPONENT = 2670


def pinned_file(path, record, *, normalize_text=False):
    data = path.read_bytes()
    if normalize_text:
        data = data.replace(b"\r\n", b"\n")
    require(len(data) == record["bytes"] and sha_bytes(data) == record["sha256"],
            f"Input differs: {path}")
    return data


def verify_video(path, entry):
    video, = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-show_entries",
        "stream=codec_name,codec_type,width,height,avg_frame_rate,nb_frames,pix_fmt,has_b_frames",
        "-of", "json", str(path),
    ]))["streams"]
    require(video == dict(codec_name="h264", codec_type="video", width=entry["size"][0],
                         height=entry["size"][1], avg_frame_rate="24/1",
                         nb_frames=str(entry["frames"]), pix_fmt="yuv420p", has_b_frames=0),
            f"Unexpected MP4 contract: {path}")
    flags = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=flags",
        "-of", "csv=p=0", str(path),
    ]).splitlines()
    require(len(flags) == entry["frames"] and
            [i for i, flag in enumerate(flags) if flag.startswith(b"K")] == list(range(0, len(flags), 24)),
            f"Unexpected GOP: {path}")


def copy_rule(member, destination):
    return f"  COPY_LARGE ~{member}~ ~{destination}~"


def project_media(base, content, candidate, metadata, removed, expected):
    tp2 = base.read(TP2).decode("utf-8-sig").replace("\r\n", "\n")
    copies = {dest: member for member, dest in COPY.findall(tp2) if dest.startswith(MEDIA)}
    rows = {row["destination"]: row for row in content["entries"] if row["destination"].startswith(MEDIA)}
    require(rows.keys() == copies.keys() and all(expected[copies[d]] == r["sha256"] for d, r in rows.items()),
            "The parent map-event inventory differs from its manifest")
    replaced = {MEDIA + entry["replaces"] for entry in candidate["media"] if entry["replaces"]}
    require(replaced == {d for d in rows if d.endswith((".mp4", ".bc1"))}, "Unexpected parent video inventory")
    exception = candidate["approved_encoding_exception"]["file"]
    require(MEDIA + exception == VINE2 + "open.mp4", "Unexpected encoding exception")
    expanded = candidate["schema_version"] == 2
    vines = ("VINE1", "VINE2", "VINE3", "VINE4") if expanded else ("VINE2",)
    vine_dirs = tuple(f"{MEDIA}AR2806/{name}/" for name in vines)
    extra_rules = [f"  MKDIR ~{folder.rstrip('/')}~" for folder in vine_dirs]
    adalon_dir = f"{MEDIA}AR2102/"
    adalon_rules = [f"  MKDIR ~{adalon_dir.rstrip('/')}~"]
    input_root = ROOT / candidate["input_root"]
    for entry in candidate["media"]:
        name = entry["file"]
        destination = MEDIA + name
        path = input_root / "media" / name
        data = pinned_file(path, entry)
        if name.endswith(".mp4"):
            verify_video(path, entry)
            if name != exception:
                require(all(flag in data for flag in (b"rc=crf", b"crf=23.0", b"ref=3",
                                                       b"scenecut=0", b"threads=6")),
                        f"Unexpected x264 options: {path}")
        old = MEDIA + entry["replaces"] if entry["replaces"] else None
        if old is None:
            vine = destination.startswith(vine_dirs)
            adalon = expanded and destination.startswith(adalon_dir)
            require((vine or adalon) and destination not in rows, f"Unexpected addition: {name}")
            if vine:
                row = dict(rows[LEGACY_VINE])
                member = f"bg2hd/payload/{row['payload_group']}/{name.removeprefix('AR2806/')}"
                extra_rules.append(copy_rule(member, destination))
            else:
                row = dict(next(item for item in content["entries"]
                                if item["component_id"] == ADALON_COMPONENT and item["destination"] == "override/AR2102.WED"))
                member = f"bg2hd/payload/{row['payload_group']}/{Path(name).name}"
                adalon_rules.append(copy_rule(member, destination))
            content["entries"].append(row)
        else:
            row = rows.pop(old)
            member = copies[old]
            if old != destination:
                require(old.endswith(".bc1") and destination == old[:-4] + ".mp4", f"Unexpected rename: {old}")
                new_member = member[:-4] + ".mp4"
                old_rule = copy_rule(member, old)
                require(tp2.count(old_rule) == 1, f"Missing copy for: {old}")
                tp2 = tp2.replace(old_rule, copy_rule(new_member, destination), 1)
                removed.add(member)
                member = new_member
        row.update(source=path.relative_to(ROOT).as_posix(), source_run=candidate["input_root"],
                   destination=destination, bytes=entry["bytes"], sha256=entry["sha256"],
                   model="CustomMapEventH264")
        rows[destination] = row
        metadata[member] = data
    anchor = f"  MKDIR ~{MEDIA}AR2806~"
    require(tp2.count(anchor) == 1, "Missing AR2806 component directory")
    tp2 = tp2.replace(anchor, "\n".join([anchor, *extra_rules]), 1)
    if expanded:
        start = tp2.index("BEGIN ~AR2102 (x4)~")
        end = tp2.index("\nBEGIN", start)
        require("DESIGNATED 2670" in tp2[start:end] and f"INCLUDE ~{ADALON_PATCH}~" not in tp2,
                "Unexpected AR2102 component")
        tp2 = (tp2[:end].rstrip() + "\n" + "\n".join(adalon_rules)
               + f"\n  INCLUDE ~{ADALON_PATCH}~\n" + map_event_config_rules("AR2102") + "\n" + tp2[end:])
        patch = candidate["adalon_script"]["patch"]
        require(patch["file"] == f"{RELEASE.relative_to(ROOT).as_posix()}/{ADALON_PATCH}",
                "Unexpected CUT44C patch path")
        metadata[ADALON_PATCH] = pinned_file(ROOT / patch["file"], patch, normalize_text=True)
        config = base.read(SHARED_CONFIG)
        require(config.count(b"'AR2100','AR2800'") == 1 and config.count(b"    AR2100 = 'AR2100/matte.alpha'") == 1,
                "Unexpected parent transition configuration")
        metadata[SHARED_CONFIG] = config.replace(b"'AR2100','AR2800'", b"'AR2100','AR2102','AR2800'").replace(
            b"    AR2100 = 'AR2100/matte.alpha'",
            b"    AR2102 = 'AR2102/matte.alpha'\n    AR2100 = 'AR2100/matte.alpha'")
    metadata[TP2] = tp2.encode("utf-8")
    return rows


def update_runtime(runtime, bundle, reconciliation, rows, candidate, base, expected, metadata):
    renderer = candidate["renderer"]
    dll_path = ROOT / candidate["input_root"] / renderer["file"]
    dll = pinned_file(dll_path, renderer)
    old, new = renderer["parent_sha256"], renderer["sha256"]
    contract = runtime["renderer"]
    water = contract["map_water_runtime"]
    require(expected[DLL] == old == water["dll_sha256"] and
            sha_bytes(base.read(DLL)) == old and
            water["build_contract"] == renderer["route2_build_contract"] and
            water["build_contract"].encode("ascii") in dll and
            all(name.encode("utf-16le") in dll for name in ("idle.mp4", "death.mp4")),
            "Renderer lineage or runtime contract differs")
    bundle_entry, = (row for row in bundle["files"] if row["path"] == DLL_NAME)
    require(bundle_entry["sha256"] == old, "Parent renderer bundle differs")
    bundle_entry.update(bytes=renderer["bytes"], sha256=new)
    metadata[DLL] = dll
    for event in contract.values():
        if isinstance(event, dict) and event.get("renderer_sha256") == old:
            event["renderer_sha256"] = new
            area = event["area"]
            root = MEDIA + ("" if area == "AR1300" else area + "/")
            event["media_sha256"] = {dest[len(root):]: row["sha256"] for dest, row in rows.items()
                                     if row["area"] == area and dest.startswith(root)}
    if candidate["schema_version"] == 2:
        contract["ar2806_vine"]["object"] = "VINE 1–4"
        adalon_root = MEDIA + "AR2102/"
        contract["ar2102_adalon"] = dict(
            component_id=ADALON_COMPONENT, area="AR2102", object="UDSILVER", config_owner="map-ar1300",
            renderer_sha256=new, required_script=candidate["adalon_script"]["destination"],
            stock_patch_sha256=candidate["adalon_script"]["installed_sha256"],
            media_sha256={dest[len(adalon_root):]: row["sha256"] for dest, row in rows.items()
                          if dest.startswith(adalon_root)})
    evidence = candidate["qa"].get("adalon", candidate["qa"]["parasites"])["file"]
    contract["active_development_install"].update(bytes=renderer["bytes"], sha256=new, qa_evidence=evidence)
    contract["reproducible_source_build"].update(
        output_bytes=renderer["bytes"], output_sha256=new, build_status="H.264 map events validated in Steam dev.")
    reconciliation["renderer"].update(sha256=new, source=dll_path.relative_to(ROOT).as_posix())
    water["dll_sha256"] = new
    evidence_bytes = json_bytes(reconciliation)
    water["evidence"].update(bytes=len(evidence_bytes), sha256=sha_bytes(evidence_bytes))
    metadata[f"{MOD}release-reconciliation.json"] = evidence_bytes


def project(base, candidate, parent_sha, gui=None, selection=CANDIDATE):
    expected = checksums(base)
    get = lambda name: json.loads(base.read(f"{MOD}{name}.json"))
    content, release, runtime, bundle, reconciliation, optimization = (
        get(name) for name in ("content", "release", "runtime-compatibility", "renderer-bundle",
                              "release-reconciliation", "optimization-release"))
    build = json.loads(base.read(BUILD))
    require(build["package_kind"] == "local-alpha-not-public" and SCOPE not in release["content_scope"],
            "Expected the local r15 package before projection")
    qa = {name: json.loads(pinned_file(ROOT / row["file"], row, normalize_text=True))
          for name, row in candidate["qa"].items()}
    expanded = candidate["schema_version"] == 2
    names = {"vine2", "parasites", "vines_x4", "adalon"} if expanded else {"vine2", "parasites"}
    require(set(qa) == names and all(row["result"] == ("playback-observed" if name == "vines_x4" else "validated")
                                     for name, row in qa.items()),
            "Missing development QA")
    approved = {"AR2806/VINE2/open.mp4": qa["vine2"]["runtime_video"],
                **{f"AR2806/{row['name']}.mp4": row["mp4"] for row in qa["parasites"]["media"]}}
    selected = {row["file"]: row["sha256"] for row in candidate["media"]}
    require(len(approved) == 7 and all(selected[name] == row["sha256"] for name, row in approved.items()),
            "The media differs from the accepted development version")
    if expanded:
        require(set(qa["vines_x4"]["assets"]) == {"VINE1", "VINE2", "VINE3", "VINE4"} and
                all(selected[f"AR2806/{name}/open.mp4"] == row["sha256"]
                    for name, row in qa["vines_x4"]["assets"].items()) and
                qa["adalon"]["video"]["fade_out_ms"] == 0 and
                qa["adalon"]["renderer_sha256"] == candidate["renderer"]["sha256"],
                "The VINE or Adalon runtime differs from development")
    metadata, removed = {}, set()
    rows = project_media(base, content, candidate, metadata, removed, expected)
    update_runtime(runtime, bundle, reconciliation, rows, candidate, base, expected, metadata)

    installer = (RELEASE / INSTALLER).read_bytes()
    require(b"bridgeMediaMatch" in installer and b"'ar0204_bridge'" in installer,
            "Installer is missing the H.264 upgrade path")
    metadata[INSTALLER] = installer
    if gui is not None:
        data = gui.read_bytes()
        require(all(item in data for item in (installer, base.read(f"{MOD}install-options.json"),
                                              base.read("bg2hd/tools/bg2hd-install-selection.ps1"))),
                "GUI must embed the updated installer and the parent selection resources")
        metadata[GUI] = data
        build["visual_installer"] = dict(bytes=len(data), sha256=sha_bytes(data))

    destinations, sizes = installed_sizes(content["entries"])
    installed = dict(destinations=destinations, by_kind=sizes, content_bytes=sum(sizes.values()),
                     renderer_manifest_bytes=sum(row["bytes"] for row in bundle["files"]))
    optimization["installed"].update(installed)
    build["installed_payload"].update(installed)
    build["renderer_dll_sha256"] = optimization["renderer_sha256"] = candidate["renderer"]["sha256"]
    build.update(source_archive_sha256=parent_sha, content_entries=len(content["entries"]), validated_in_game=False)
    release["manifest_files"].append(selection)
    release["content_scope"][SCOPE] = selection
    release["blocking_conditions"].append("custom-animation-h264-packaged-lifecycle-pending")
    metadata[MOD + Path(selection).name] = json_bytes(candidate)
    changelog = base.read("CHANGELOG.md").decode("utf-8").replace("\r\n", "\n")
    heading = f"## {build['version']} — candidat local\n\n"
    require(changelog.count(heading) == 1, "Missing current release changelog")
    note = ("- Réencode les animations de carte en H.264, ajoute les quatre VINE x4 et anime la transformation d’Adalon.\n"
            if expanded else "- Réencode les animations de carte en H.264, dont les trois parasites, et ajoute VINE 2 x4.\n")
    metadata["CHANGELOG.md"] = changelog.replace(heading, heading + note, 1).encode("utf-8")
    for name, value in (("content", content), ("release", release), ("runtime-compatibility", runtime),
                        ("renderer-bundle", bundle), ("optimization-release", optimization)):
        metadata[f"{MOD}{name}.json"] = json_bytes(value)
    build["content_manifest_sha256"] = sha_bytes(metadata[f"{MOD}content.json"])
    build["archive_payload_files"] = sum(name.startswith("bg2hd/payload/")
                                        for name in (set(base.namelist()) - removed) | metadata.keys())
    metadata[BUILD] = json_bytes(build)
    return metadata, removed


def verify_projection(read, names, candidate, selection=CANDIDATE):
    release = json.loads(read(f"{MOD}release.json"))
    require(release["content_scope"][SCOPE] == selection, "H.264 selection is missing")
    copies = {dest: member for member, dest in COPY.findall(read(TP2).decode("utf-8"))
              if dest.startswith(MEDIA)}
    rows = {row["destination"]: row for row in json.loads(read(f"{MOD}content.json"))["entries"]
            if row["destination"].startswith(MEDIA)}
    require(copies.keys() == rows.keys() and all(member in names for member in copies.values()),
            "Projected media and installer copy rules differ")
    videos = {dest for dest in copies if dest.endswith((".mp4", ".bc1", ".bc3"))}
    require(videos == {MEDIA + e["file"] for e in candidate["media"] if e["file"].endswith(".mp4")},
            "Projected video inventory differs")
    for entry in candidate["media"]:
        dest = MEDIA + entry["file"]
        data = read(copies[dest])
        require((len(data), sha_bytes(data)) == (entry["bytes"], entry["sha256"]) ==
                (rows[dest]["bytes"], rows[dest]["sha256"]), f"Projected media differs: {dest}")
    runtime = json.loads(read(f"{MOD}runtime-compatibility.json"))["renderer"]
    require(runtime["ar1300_bridge"]["media_sha256"] and
            all(digest == rows[MEDIA + "AR2806/" + name]["sha256"]
                for name, digest in runtime["ar2806_vine"]["media_sha256"].items()) and
            sha_bytes(read(DLL)) == candidate["renderer"]["sha256"],
            "Projected upgrade inventory or renderer differs")
    if candidate["schema_version"] == 2:
        adalon = runtime["ar2102_adalon"]
        require(adalon["renderer_sha256"] == candidate["renderer"]["sha256"] and
                adalon["media_sha256"] == {e["file"].removeprefix("AR2102/"): e["sha256"]
                                          for e in candidate["media"] if e["file"].startswith("AR2102/")} and
                sha_bytes(read(ADALON_PATCH)) == candidate["adalon_script"]["patch"]["sha256"],
                "Projected Adalon patch, media or renderer differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", action="store_true")
    parser.add_argument("--gui", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--v2", action="store_true", help="Include Adalon and all four x4 VINE assets")
    args = parser.parse_args()
    if not args.plan and (args.gui is None or args.output is None):
        parser.error("--gui and --output are required for an archive")
    selection = CANDIDATE_V2 if args.v2 else CANDIDATE
    candidate = json.loads((RELEASE / selection).read_bytes())
    parent = candidate["parent_archive"]
    source = ROOT / parent["path"]
    require(source.stat().st_size == parent["bytes"] and
            source.with_suffix(".zip.sha256").read_text().split()[0].upper() == parent["sha256"],
            "The parent archive receipt differs")
    if not args.plan:
        require(sha(source) == parent["sha256"], "The parent ZIP differs")
    with zipfile.ZipFile(source) as base:
        metadata, removed = project(base, candidate, parent["sha256"], args.gui, selection)
        names = (set(base.namelist()) - removed) | metadata.keys()
        verify_projection(lambda name: metadata[name] if name in metadata else base.read(name), names, candidate, selection)
        if args.plan:
            print(json.dumps({"selected_videos": sum(e["file"].endswith(".mp4") for e in candidate["media"]),
                             "removed_bc1": len(removed), "pending_x4": candidate.get("follow_up_x4", []),
                             "changed_members": len(metadata), "gui_verified": args.gui is not None}, indent=2))
            return

        output = args.output.resolve()
        partial = output.with_suffix(".partial.zip")
        sidecar = output.with_suffix(".zip.sha256")
        require(not any(path.exists() for path in (output, partial, sidecar)), "Choose a new output path")
        expected = checksums(base)
        for name in removed:
            del expected[name]
        expected.update({name: sha_bytes(data) for name, data in metadata.items()})
        metadata[CHECKS] = "".join(f"{digest}  {name}\n" for name, digest in sorted(expected.items())).encode("ascii")
        output.parent.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(partial, "x") as archive:
            for name in sorted(names):
                if name in metadata:
                    info = zipfile.ZipInfo(name, ZIP_EPOCH)
                    info.external_attr = base.getinfo(name).external_attr if name in base.NameToInfo else 0o644 << 16
                    archive.writestr(info, metadata[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
                else:
                    transfer_entry(base, archive, base.getinfo(name), fixed_timestamp=True)
    with zipfile.ZipFile(partial) as archive:
        require(checksums(archive) == expected, "Projected ZIP checksums differ")
        verify_projection(archive.read, set(archive.namelist()), candidate, selection)
    digest = sha(partial)
    partial.rename(output)
    with sidecar.open("x", encoding="ascii") as stream:
        stream.write(f"{digest}  {output.name}\n")
    print(output)


if __name__ == "__main__":
    main()
