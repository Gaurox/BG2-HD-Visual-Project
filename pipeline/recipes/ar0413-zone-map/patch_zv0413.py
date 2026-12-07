"""Reproduce the Steam-validated AR0413 x1 terrain-bank fix."""

import argparse
import hashlib
import struct
from pathlib import Path


ORIGINAL_SHA256 = "df08eeab59ed4c0b584740f99e9cf7233c25a3531fa32b344b7123d35693b77f"
PATCHED_SHA256 = "51ca70fcd0ea2acdec01fec486457f707155fb35fc0d3a5d1d883cb386c94ee6"
TILE_IDS = (55, 56, 57, 58, 59, 78, 79, 80, 82, 83, 107, 108)
HEADER_SIZE = 24
TILE_ENTRY = struct.Struct("<iii")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    data = bytearray(args.original.read_bytes())
    if hashlib.sha256(data).hexdigest() != ORIGINAL_SHA256:
        parser.error("input must be the stock-derived ZV0413.TIS x1 terrain bank")
    donor = TILE_ENTRY.unpack_from(data, HEADER_SIZE + 54 * TILE_ENTRY.size)
    for tile in TILE_IDS:
        TILE_ENTRY.pack_into(data, HEADER_SIZE + tile * TILE_ENTRY.size, *donor)
    if hashlib.sha256(data).hexdigest() != PATCHED_SHA256:
        raise RuntimeError("patch differs from the Steam-validated file")
    with args.output.open("xb") as output:
        output.write(data)


if __name__ == "__main__":
    main()
