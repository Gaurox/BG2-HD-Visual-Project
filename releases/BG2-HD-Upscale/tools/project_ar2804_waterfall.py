"""Project and verify the accepted AR2804 waterfall on the beta.2 r5 successor."""

import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile

from build_volume_candidate import COPY, DLL, MOD, RELEASE, ROOT, TP2, installed_sizes, json_bytes, require, sha_bytes


CONTENT = MOD + "content.json"
RELEASE_MEMBER = MOD + "release.json"
OPTIMIZATION = MOD + "optimization-release.json"
RUNTIME = MOD + "runtime-compatibility.json"
SCOPE = "required_ar2804_waterfall_candidate"


def load_candidate():
    release = json.loads((RELEASE / "manifests/release.json").read_bytes())
    path = release["content_scope"][SCOPE]
    require(path in release["manifest_files"], "AR2804 waterfall candidate is missing from release.json")
    candidate_bytes = (RELEASE / path).read_bytes()
    candidate = json.loads(candidate_bytes)
    require(candidate["selection"] == "user-accepted" and candidate["component_id"] == 3166,
            "AR2804 waterfall candidate is not the accepted component 3166")
    return path, candidate_bytes, candidate


def pinned(item):
    payload = (ROOT / item["path"]).read_bytes()
    require((len(payload), sha_bytes(payload)) == (item["bytes"], item["sha256"]),
            f"AR2804 waterfall source differs from validation: {item['path']}")
    return payload


def member_for(candidate, destination):
    return f"bg2hd/payload/{candidate['payload_group']}/{Path(destination).name}"


def component_rules(tp2, candidate):
    text = tp2.decode("utf-8-sig").replace("\r\n", "\n")
    blocks = re.split(r"(?m)(?=^BEGIN )", text)
    component = candidate["component_id"]
    position, = [i for i, block in enumerate(blocks) if re.search(rf"(?m)^  DESIGNATED {component}$", block)]
    return blocks, position


def refresh_entry(candidate):
    return {
        "component_id": candidate["component_id"],
        "files": {destination: pin["sha256"]
                  for destination, pin in (candidate["requires"] | candidate["files"]).items()},
    }


def verify_projection(read, candidate_path, candidate_bytes, candidate):
    require(read(MOD + Path(candidate_path).name) == candidate_bytes, "AR2804 waterfall candidate differs in package")
    release = json.loads(read(RELEASE_MEMBER))
    require(release["content_scope"].get(SCOPE) == candidate_path and candidate_path in release["manifest_files"],
            "AR2804 waterfall candidate not declared in packaged release.json")
    require(b"AAX4GRP1" in read(DLL), "Packaged renderer does not support grouped area animations")
    runtime = json.loads(read(RUNTIME))
    refresh = runtime["renderer"]["startup_loading"]["refresh_components"]
    require([entry for entry in refresh if entry["component_id"] == candidate["component_id"]] ==
            [refresh_entry(candidate)], "AR2804 waterfall is not refreshed on package upgrades")
    rows = json.loads(read(CONTENT))["entries"]
    blocks, position = component_rules(read(TP2), candidate)
    all_rules = [(source, dest.lower()) for source, dest in COPY.findall("".join(blocks))]
    local_rules = COPY.findall(blocks[position])
    for destination, pin in (candidate["requires"] | candidate["files"]).items():
        member = member_for(candidate, destination)
        matches = [row for row in rows if row["destination"].lower() == destination.lower()]
        require(len(matches) == 1, f"AR2804 waterfall destination missing or duplicated: {destination}")
        row = matches[0]
        require((row["component_id"], row["payload_group"], row["bytes"], row["sha256"]) ==
                (candidate["component_id"], candidate["payload_group"], pin["bytes"], pin["sha256"]),
                f"AR2804 waterfall inventory differs: {destination}")
        require(local_rules.count((member, destination)) == 1 and
                sum(target == destination.lower() for _, target in all_rules) == 1,
                f"AR2804 waterfall install rule missing or duplicated: {destination}")
        asset = read(member)
        require((len(asset), sha_bytes(asset)) == (pin["bytes"], pin["sha256"]),
                f"AR2804 waterfall payload differs from the accepted bytes: {member}")


def project_ar2804_waterfall(base, build, metadata):
    path, candidate_bytes, candidate = load_candidate()

    def read(name):
        return metadata[name] if name in metadata else base.read(name)

    qa = json.loads(pinned(candidate["qa"]))
    pins = candidate["requires"] | candidate["files"]
    require(qa["result"] == "validated" and qa["installed_sha256"] ==
            {destination: pin["sha256"] for destination, pin in pins.items()},
            "AR2804 waterfall pins do not match the user-validated Steam installation")
    content = json.loads(read(CONTENT))
    rows = content["entries"]
    existing = {row["destination"].lower() for row in rows}
    files = candidate["files"]
    included = [destination for destination in files if destination.lower() in existing]
    if included:
        require(len(included) == len(files), "Incomplete AR2804 waterfall in parent package")
        verify_projection(read, path, candidate_bytes, candidate)
        return

    blocks, position = component_rules(read(TP2), candidate)
    copies = []
    for destination, item in files.items():
        member = member_for(candidate, destination)
        require(member not in base.NameToInfo and member not in metadata, f"Duplicate payload member: {member}")
        metadata[member] = pinned(item)
        copies.append(f"  COPY_LARGE ~{member}~ ~{destination}~\n")
        rows.append(dict(
            component_id=candidate["component_id"], component_label=candidate["component_label"],
            payload_group=candidate["payload_group"], kind="area-animation", area=candidate["area"],
            source=item["path"], source_run=Path(item["path"]).parent.as_posix(), destination=destination,
            bytes=item["bytes"], sha256=item["sha256"], qa_status="validated",
            scale=candidate["runtime"]["scale"], model=item["model"],
            install_order=candidate["component_id"], replaces_component_output=False,
        ))
    blocks[position] = blocks[position].rstrip("\n") + "\n" + "".join(copies) + "\n"
    metadata[TP2] = "".join(blocks).encode("utf-8")
    metadata[CONTENT] = json_bytes(content)
    optimization = json.loads(read(OPTIMIZATION))
    destinations, kind_sizes = installed_sizes(rows)
    totals = dict(destinations=destinations, by_kind=kind_sizes, content_bytes=sum(kind_sizes.values()))
    optimization["installed"].update(totals)
    build["installed_payload"].update(totals)
    build["archive_payload_files"] += len(files)
    build.update(content_entries=len(rows), content_manifest_sha256=sha_bytes(metadata[CONTENT]))
    metadata[OPTIMIZATION] = json_bytes(optimization)
    release = json.loads(read(RELEASE_MEMBER))
    if path not in release["manifest_files"]:
        release["manifest_files"].append(path)
    release["content_scope"][SCOPE] = path
    metadata[RELEASE_MEMBER] = json_bytes(release)
    metadata[MOD + Path(path).name] = candidate_bytes
    runtime = json.loads(read(RUNTIME))
    refresh = runtime["renderer"]["startup_loading"]["refresh_components"]
    require(not any(entry["component_id"] == candidate["component_id"] for entry in refresh),
            "AR2804 waterfall refresh already exists without the matching payload")
    refresh.append(refresh_entry(candidate))
    metadata[RUNTIME] = json_bytes(runtime)
    verify_projection(read, path, candidate_bytes, candidate)


def verify_ar2804_waterfall_archive(archive):
    verify_projection(archive.read, *load_candidate())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    with ZipFile(args.archive) as archive:
        verify_ar2804_waterfall_archive(archive)
    print("AR2804_WATERFALL=PASSED")
