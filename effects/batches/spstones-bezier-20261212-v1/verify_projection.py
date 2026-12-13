"""Verify the approved Stoneskin projection and the 38 retained upscale effects."""
from argparse import ArgumentParser
from collections import defaultdict
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import struct
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
EFFECTS = "iee-assets/effects/"


def digest(data):
    return len(data), hashlib.sha256(data).hexdigest().upper()


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Package:
    def __init__(self, path, stack):
        self.root = path
        self.entries = None
        if path.is_file():
            self.archive = stack.enter_context(ZipFile(path))
            content = json.loads(self.archive.read("bg2hd/manifests/content.json"))
            self.entries = defaultdict(list)
            for entry in content["entries"]:
                destination = entry["destination"].replace("\\", "/").lower()
                self.entries[destination].append(entry)

    def contents(self, destination):
        if self.entries is None:
            file = self.root / destination
            return [file.read_bytes()] if file.is_file() else []
        blobs = []
        for entry in self.entries[destination.lower()]:
            member = f"bg2hd/payload/{entry['payload_group']}/{Path(destination).name}"
            blob = self.archive.read(member)
            require(digest(blob) == (entry["bytes"], entry["sha256"].upper()), member)
            blobs.append(blob)
        return blobs

    def unique(self, destination):
        blobs = self.contents(destination)
        require(len(blobs) == 1, f"Expected exactly one {destination} in {self.root}")
        return blobs[0]


def registry_records(raw):
    magic, version, scale, count, reserved = struct.unpack_from("<8sIIII", raw)
    require((magic, version, scale, reserved) == (b"IEEEFX4\0", 4, 4, 0), "Expected effect registry v4")
    end = len(raw) - 4*count
    scales = struct.unpack_from(f"<{count}I", raw, end)
    offset = 24
    records = {}
    for image_scale in scales:
        ref, frames, cycles = struct.unpack_from("<8sII", raw, offset)
        ref = ref.rstrip(b"\0").decode("ascii")
        offset += 16
        size_end = offset + 8*frames
        sizes = tuple(struct.iter_unpack("<II", raw[offset:size_end]))
        offset = size_end
        for _ in range(cycles):
            slots, = struct.unpack_from("<I", raw, offset)
            offset += 4 + 4*slots
        max_phases, = struct.unpack_from("<I", raw, offset+16)
        offset += 20 + 4*cycles*max_phases
        alternatives, = struct.unpack_from("<I", raw, offset)
        offset += 4
        for _ in range(alternatives):
            _, phases = struct.unpack_from("<II", raw, offset)
            offset += 8 + 4*phases
        require(ref not in records, f"Duplicate registry record: {ref}")
        records[ref] = (image_scale, sizes, raw[size_end:offset])
    require(offset == end, "Invalid registry length")
    return records


def catalogue(pack):
    manifest = json.loads(pack.unique(EFFECTS + "manifest.json"))
    raw_registry = pack.unique(EFFECTS + manifest["registry"])
    require(digest(raw_registry) == (manifest["registry_bytes"], manifest["registry_sha256"].upper()),
            f"Manifest/registry mismatch in {pack.root}")
    resources = {r["resref"]: r for r in manifest["resources"]}
    frames = defaultdict(list)
    columns = ("asset", "resource_frame", "logical_size_x1", "physical_size_x4",
               "source_centre_x1", "bytes", "sha256")
    for frame in manifest["frames"]:
        frames[frame["resref"]].append({name: frame.get(name) for name in columns})
    return registry_records(raw_registry), resources, frames


def verify(base, candidate, scope, contract):
    registry, resources, frames = catalogue(base)
    new_registry, new_resources, new_frames = catalogue(candidate)
    for ref in scope["restored_resrefs"]:
        require(new_registry.get(ref) == registry[ref], f"Registry contract changed: {ref}")
        require(new_resources.get(ref) == resources[ref], f"Resource metadata changed: {ref}")
        require(new_frames.get(ref) == frames[ref], f"Texture hashes or geometry changed: {ref}")
        destination = f"override/{ref}.bam"
        require(candidate.unique(destination) == base.unique(destination), f"Carrier changed: {ref}")

    for name in scope["removed_test_controllers"]:
        destination = f"override/{name}"
        require(candidate.contents(destination) == base.contents(destination), f"Trial VVC differs: {name}")

    ref = contract["resref"]
    image_scale, sizes, playback = new_registry[ref]
    require(image_scale == contract["scale"], "SPSTONES scale differs from the accepted result")
    require(playback == registry[ref][2], "SPSTONES playback differs from r5")
    require(sizes == (tuple(contract["logical_size_x1"]),) * contract["phase_count"],
            "SPSTONES dimensions differ from the accepted result")
    require(new_resources[ref]["rgb_encoding"] == contract["rgb_encoding"], "SPSTONES encoding mismatch")
    texture_list = new_frames[ref]
    require([frame["sha256"] for frame in texture_list] == contract["frames_sha256"],
            "SPSTONES must have the 70 approved texture hashes")
    require(all(frame["source_centre_x1"] == contract["anchor_x1"] for frame in texture_list),
            "SPSTONES anchors differ from the accepted result")
    require(digest(candidate.unique(f"override/{ref}.bam"))[1] == contract["carrier_sha256"],
            "SPSTONES carrier differs from the accepted result")
    print(f"{len(scope['restored_resrefs'])} upscale effects verified against r5; SPSTONES projection verified")


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("r5_zip", type=Path)
    parser.add_argument("candidate", type=Path, help="Local installer ZIP or Steam dev game root")
    args = parser.parse_args()
    require(args.r5_zip.is_file(), f"Missing r5 ZIP: {args.r5_zip}")
    require(args.candidate.is_file() or args.candidate.is_dir(), f"Missing candidate: {args.candidate}")
    with ExitStack() as stack:
        verify(Package(args.r5_zip, stack), Package(args.candidate, stack),
               json.loads((HERE / "release-scope.json").read_bytes()),
               json.loads((HERE / "contract.json").read_bytes()))


if __name__ == "__main__":
    main()
