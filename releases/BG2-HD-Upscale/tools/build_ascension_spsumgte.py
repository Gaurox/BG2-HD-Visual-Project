"""Rewrite the HD SPSUMGTE.bam in the storage form of the original: RLE frames inside BAMC, same pixels.

Ascension 2.1.0 (make_blank_bam_copy) refuses a plain BAM and does not blank raw frames.
"""
import json
import struct
import zlib

from build_volume_candidate import ROOT, RELEASE, require, sha_bytes

LOT = RELEASE / 'release-inputs/ascension-spsumgte-20261223-v1'
SOURCE = RELEASE / 'release-inputs/effects/runtime-20261110-v1/SPSUMGTE.bam'


def unpack(raw):
    return zlib.decompress(raw[12:]) if raw[:8] == b'BAMCV1  ' else raw


def read(raw):
    """Header, frame entries, palette, cycle and lookup bytes, decoded pixels."""
    data = unpack(raw)
    require(data[:8] == b'BAM V1  ', 'Unexpected BAM')
    count, cycles, transparent = struct.unpack_from('<HBB', data, 8)
    entries, palette, lookup = struct.unpack_from('<III', data, 12)
    require(entries < palette < lookup, 'Unexpected BAM layout')
    frames, pixels = [], []
    for index in range(count):
        width, height, x, y, offset = struct.unpack_from('<HHhhI', data, entries + index * 12)
        start, size = offset & 0x7FFFFFFF, width * height
        if offset >> 31:
            decoded = data[start:start + size]
        else:
            out, at = bytearray(), start
            while len(out) < size:
                value = data[at]
                if value == transparent:
                    out += bytes([transparent]) * (data[at + 1] + 1)
                    at += 2
                else:
                    out.append(value)
                    at += 1
            decoded = bytes(out)
        require(len(decoded) == size, f'Truncated frame {index}')
        frames.append((width, height, x, y, start))
        pixels.append(decoded)
    first = min(frame[4] for frame in frames)
    return data[:first], entries, transparent, frames, pixels


def encode(pixels, transparent):
    out, at = bytearray(), 0
    while at < len(pixels):
        if pixels[at] != transparent:
            out.append(pixels[at])
            at += 1
            continue
        run = 1
        while run < 256 and at + run < len(pixels) and pixels[at + run] == transparent:
            run += 1
        out += bytes([transparent, run - 1])
        at += run
    return bytes(out)


def build(raw):
    head, entries, transparent, frames, pixels = read(raw)
    data, known = bytearray(head), {}
    for index, (width, height, x, y, _) in enumerate(frames):
        if pixels[index] not in known:
            known[pixels[index]] = len(data)
            data += encode(pixels[index], transparent)
        struct.pack_into('<HHhhI', data, entries + index * 12, width, height, x, y, known[pixels[index]])
    result = b'BAMCV1  ' + struct.pack('<I', len(data)) + zlib.compress(bytes(data), 9)
    before, after = read(raw), read(result)
    require([f[:4] for f in before[3]] == [f[:4] for f in after[3]] and before[4] == after[4], 'Pixels changed')
    require(before[0][:entries] == after[0][:entries], 'Header changed')
    tail = entries + len(frames) * 12
    require(before[0][tail:] == after[0][tail:], 'Cycles, palette or lookup changed')
    return result


if __name__ == '__main__':
    source = SOURCE.read_bytes()
    output = build(source)
    LOT.mkdir(parents=True, exist_ok=True)
    (LOT / 'SPSUMGTE.bam').write_bytes(output)
    print(json.dumps({'source': [len(source), sha_bytes(source)], 'output': [len(output), sha_bytes(output)]}, indent=2))
