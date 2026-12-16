"""Envelope IEECSZN V10 for V7 Q3m partner leaves (format of installed catalog shards).

Layout: '<8s4I' (IEECSZN, 10, scale 2, stored, logical) + zlib(metadata) + planes.
metadata = the V7 leaf without its plane bytes (headers, profiles, cycles unchanged);
plane codecs become 2 (zlib) when smaller, else 0 (raw). Planes keep V7 order.
Runtime reader: creature_sprite_x2.cpp parse_registry (compact branch).

python palette_compact_registry.py <v7.registry> <out.registry>
"""
from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

import palette_registry as v6
import run_creature_sprite_x2 as registry
from palette_q3m_partners import PROFILE_BYTES

MAGIC = b"IEECSZN\0"
VERSION = 10
RAW, XPRESS, ZLIB = 0, 1, 2
LEAF_VERSION = 7
SDF_LEAF_VERSION = 9  # V7 + per-frame SDF (u8) and nearest-material (u32) planes, padded by 6 px
SDF_PAD = 6


def _require(ok, label):
    if not ok:
        raise ValueError("IEECSZN " + label)


def compact(raw: bytes, *, level: int = 9) -> bytes:
    """Convert one V7 or V9 leaf (XPRESS or raw planes) into the IEECSZN V10 envelope."""
    magic, version, scale, count, animation, _pid, _rule = struct.unpack_from("<8s6I", raw, 0)
    _require(magic == registry.XN_REGISTRY_MAGIC and version in (LEAF_VERSION, SDF_LEAF_VERSION) and scale == 2
             and animation == 0xFFFF, "V7 leaf header")
    sdf = version == SDF_LEAF_VERSION
    meta, planes, pos = bytearray(raw[:32]), bytearray(), 32
    with v6._Codec(compress=False) as codec:
        for _ in range(count):
            _ref, _src, frames, cycles = struct.unpack_from("<8s32sII", raw, pos)
            meta += raw[pos:pos + 48 + PROFILE_BYTES]; pos += 48 + PROFILE_BYTES
            for _ in range(frames):
                f = list(v6.FRAME.unpack_from(raw, pos)); pos += v6.FRAME.size
                w, h, codec0, present, stored0 = f[0], f[1], f[5], f[6], f[8]
                stored1, codec1 = f[8 + 1 + 256 + 1], f[8 + 1 + 256 + 2]
                logical = w * h * 4
                planes_in = [(stored0, codec0, logical), (stored1, codec1, logical if present else 0)]
                if sdf:
                    pixels = (2 * w + 2 * SDF_PAD) * (2 * h + 2 * SDF_PAD)
                    for length in (pixels, pixels * 4):
                        size, code = struct.unpack_from("<IB", raw, pos)
                        _require(raw[pos + 5:pos + 8] == bytes(3), "SDF header"); pos += 8
                        planes_in.append((size, code, length))
                out = []
                for stored, code, n in planes_in:
                    data = raw[pos:pos + stored]; pos += stored
                    _require(len(data) == stored, "truncated plane")
                    if not n:
                        _require(stored == 0 and code == RAW, "absent plane"); out.append((b"", RAW)); continue
                    plain = data if code == RAW else codec.decode(data, n)
                    _require(len(plain) == n and code in (RAW, XPRESS), "plane codec/length")
                    packed = zlib.compress(plain, level)
                    out.append((packed, ZLIB) if len(packed) < n else (plain, RAW))
                f[5], f[8] = out[0][1], len(out[0][0])
                f[8 + 1 + 256 + 1], f[8 + 1 + 256 + 2] = len(out[1][0]), out[1][1]
                meta += v6.FRAME.pack(*f)
                for packed, code in out[2:]:
                    meta += struct.pack("<IB3x", len(packed), code)
                planes += b"".join(p for p, _ in out)
            for _ in range(cycles):
                (slots,) = struct.unpack_from("<I", raw, pos)
                meta += raw[pos:pos + 4 + 4 * slots]; pos += 4 + 4 * slots
    _require(pos == len(raw), "trailing V7 bytes")
    stored = zlib.compress(bytes(meta), level)
    return struct.pack("<8s4I", MAGIC, VERSION, 2, len(stored), len(meta)) + stored + bytes(planes)


def expand_metadata(raw: bytes) -> tuple[bytes, bytes]:
    """Inverse of the envelope header: (metadata, planes) for comparisons."""
    magic, version, scale, stored, logical = struct.unpack_from("<8s4I", raw, 0)
    _require(magic == MAGIC and version == VERSION and scale == 2, "envelope header")
    meta = zlib.decompress(raw[24:24 + stored])
    _require(len(meta) == logical, "metadata length")
    return meta, raw[24 + stored:]


def expand(raw: bytes) -> bytes:
    """Inverse of compact(): IEECSZN V10 -> V7 leaf with raw (codec 0) planes, readable by
    palette_partner_registry.inspect. Logical planes are preserved exactly."""
    meta, planes = expand_metadata(raw)
    magic, version, scale, count, animation, _pid, _rule = struct.unpack_from("<8s6I", meta, 0)
    _require(magic == registry.XN_REGISTRY_MAGIC and version in (LEAF_VERSION, SDF_LEAF_VERSION) and scale == 2
             and animation == 0xFFFF, "V7 metadata header")
    sdf = version == SDF_LEAF_VERSION
    out, pos, off = bytearray(meta[:32]), 32, 0
    for _ in range(count):
        _ref, _src, frames, cycles = struct.unpack_from("<8s32sII", meta, pos)
        out += meta[pos:pos + 48 + PROFILE_BYTES]; pos += 48 + PROFILE_BYTES
        for _ in range(frames):
            f = list(v6.FRAME.unpack_from(meta, pos)); pos += v6.FRAME.size
            logical = f[0] * f[1] * 4
            sdf_headers = []
            if sdf:
                pixels = (2 * f[0] + 2 * SDF_PAD) * (2 * f[1] + 2 * SDF_PAD)
                for length in (pixels, pixels * 4):
                    size, code = struct.unpack_from("<IB", meta, pos); pos += 8
                    sdf_headers.append((size, code, length))
            data = []
            for size_at, codec_at, present in ((8, 5, True), (266, 267, bool(f[6]))):
                stored, code = f[size_at], f[codec_at]
                blob = planes[off:off + stored]; off += stored
                _require(len(blob) == stored, "truncated V10 plane")
                if not present:
                    _require(stored == 0 and code == RAW, "absent plane"); data.append(b""); continue
                plain = blob if code == RAW else zlib.decompress(blob)
                _require(code in (RAW, ZLIB) and len(plain) == logical, "V10 plane codec/length")
                f[size_at], f[codec_at] = logical, RAW
                data.append(plain)
            extra = []
            for size, code, length in sdf_headers:  # stored after the index and fraction planes
                blob = planes[off:off + size]; off += size
                _require(len(blob) == size and code in (RAW, ZLIB), "V10 SDF plane")
                plain = blob if code == RAW else zlib.decompress(blob)
                _require(len(plain) == length, "V10 SDF length")
                extra.append(plain)
            out += v6.FRAME.pack(*f)
            for plain in extra:
                out += struct.pack("<IB3x", len(plain), RAW)
            out += data[0] + data[1] + b"".join(extra)
        for _ in range(cycles):
            (slots,) = struct.unpack_from("<I", meta, pos)
            out += meta[pos:pos + 4 + 4 * slots]; pos += 4 + 4 * slots
    _require(pos == len(meta) and off == len(planes), "trailing V10 bytes")
    return bytes(out)


if __name__ == "__main__":
    source, destination = map(Path, sys.argv[1:3])
    _require(not destination.exists(), "fresh destination required")
    destination.write_bytes(compact(source.read_bytes()))
    print(destination, destination.stat().st_size)
