"""Build the validated OH7300 ×2 fog fix in a new staging directory.

Inputs are the original v4 area registry and its AAX4RUN1 seek index.
The installed Effects carrier and the shared animation archive are read-only.
"""

from __future__ import annotations

import argparse
import struct
import zlib
from pathlib import Path

from bam_export import decode_bam, load_bam
from bg2lib import load_key
from build_fused_area_animation_carrier import are_occurrence, extract_area, require


ORIGINAL = b"OHHNECR\0"
ALIAS = b"OH73NECR"
REGISTRY = "AreaAnimations-X4.registry"
INDEX_HEADER = struct.Struct("<8sQII")
INDEX_ROW_BYTES = 56


def patch_area(area: bytes) -> bytes:
    require(area[:8] == b"AREAV1.0", "OH7300 ARE V1.0 requis")
    count = struct.unpack_from("<I", area, 0xAC)[0]
    placements = [are_occurrence(area, index) for index in range(count)]
    fog = [item["offset"] + 0x28 for item in placements if item["resref"] == "OHHNECR"]
    require(len(fog) == 14, f"OH7300 : 14 occurrences attendues, {len(fog)} trouvées")
    patched = bytearray(area)
    for offset in fog:
        patched[offset:offset + 8] = ALIAS
    return bytes(patched)


def build(registry: bytes, index: bytes, area: bytes, bam: bytes) -> dict[str, bytes]:
    require(registry[:16] == struct.pack("<8sII", b"IEEAAX4\0", 4, 4), "registre v4 requis")
    require(registry.count(ORIGINAL) == 1 and ALIAS not in registry, "entrée OHHNECR ambiguë")
    offset = registry.index(ORIGINAL)
    frame_count, cycle_count = struct.unpack_from("<II", registry, offset + 8)
    scale, = struct.unpack_from("<I", registry, offset + 52)
    require((frame_count, cycle_count, scale) == (31, 1, 2), "contrat OHHNECR inattendu")
    sizes = list(struct.iter_unpack("<II", registry[offset + 56:offset + 56 + frame_count * 8]))
    native_frames, _, _ = decode_bam(bam)
    require(len(native_frames) == 11 and [frame[0].shape[::-1] for frame in native_frames] == sizes[:11],
            "le BAM d'origine doit avoir la géométrie native du pack OH7300")

    magic, archive_size, registry_crc, total_frames = INDEX_HEADER.unpack_from(index)
    require(magic == b"AAX4RUN1" and registry_crc == zlib.crc32(registry)
            and total_frames == 283 and len(index) == INDEX_HEADER.size + total_frames * INDEX_ROW_BYTES,
            "index OH7300 incompatible avec le registre source")
    for ordinal, (width, height) in enumerate(sizes, start=total_frames - frame_count):
        stored = struct.unpack_from("<II", index, INDEX_HEADER.size + ordinal * INDEX_ROW_BYTES)
        require(stored == (width * scale, height * scale), f"géométrie index inattendue à la frame {ordinal}")
    patched_registry = registry.replace(ORIGINAL, ALIAS)
    patched_index = INDEX_HEADER.pack(magic, archive_size, zlib.crc32(patched_registry), total_frames)
    return {
        "override/OH7300.ARE": patch_area(area),
        "override/OH73NECR.bam": bam,
        f"iee-assets/areas/OH7300/{REGISTRY}": patched_registry,
        "iee-assets/area-animation-pack/OH7300.index": patched_index + index[INDEX_HEADER.size:],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--area", type=Path, help="OH7300.ARE du candidat si déjà modifié")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    bifs, resources = load_key()
    require(not any(name.upper() == "OH73NECR" and kind == 0x3E8 for name, kind, _ in resources),
            "le nom OH73NECR est déjà présent dans chitin.key")
    source, = [entry for entry in resources if entry[0].upper() == "OHHNECR" and entry[1] == 0x3E8]
    area = args.area.read_bytes() if args.area else extract_area("OH7300")
    outputs = build(args.registry.read_bytes(), args.index.read_bytes(), area, load_bam(bifs, source))
    args.out.mkdir(parents=True, exist_ok=False)
    for relative, payload in outputs.items():
        target = args.out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)


if __name__ == "__main__":
    main()
