"""Build compact x2 shards for CHFB1 (V6), MOGH (V7), and MAKH (V9).

IEECSZN V10: <8sIIII> (magic, version, scale, metadata zlib bytes,
metadata logical bytes), one zlib metadata stream, then independent planes in
frame order. Metadata uses the original IEECSXN header order, omits plane
payloads, and records the new plane storage lengths and codecs (raw=0, zlib=2).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import struct
import subprocess
import sys
import zlib

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
import palette_registry as palette
from palette_q3m_partners import PROFILE_BYTES

SOURCES = ROOT / 'sprite/.work/q3m-monster-g2-palettes-x2-20261007-v1/combined/iee-assets/creature-sprites'
FAMILIES = {'CHFB1': (6, 23), 'MOGH': (7, 4), 'MAKH': (9, 12)}


def identify(path):
    with path.open('rb') as stream:
        prefix = stream.read(40)
    ref = prefix[32:40].rstrip(b'\0').decode('ascii', errors='replace')
    family = next((name for name in FAMILIES if ref.startswith(name)), None)
    if family and struct.unpack_from('<8sII', prefix) == (b'IEECSXN\0', FAMILIES[family][0], 2):
        return family, ref, path
    return None


def compact(raw):
    offset = 0

    def take(size):
        nonlocal offset
        if size > len(raw) - offset:
            raise ValueError('truncated source shard')
        data = raw[offset:offset + size]
        offset += size
        return data

    header = take(32)
    magic, version, scale, resources, animation, _, _ = struct.unpack('<8s6I', header)
    if magic != b'IEECSXN\0' or version not in (6, 7, 9) or scale != 2 or animation != 0xffff:
        raise ValueError('unsupported source shard')
    metadata = bytearray(header)
    planes = bytearray()

    with palette._Codec(compress=False) as decoder:
        def append_plane(descriptor, size_at, codec_at, logical_size):
            stored_size, = struct.unpack_from('<I', descriptor, size_at)
            pixels = palette._decode_plane(descriptor[codec_at], take(stored_size), logical_size, decoder)
            encoded = zlib.compress(pixels, 9)
            use_zlib = len(encoded) < len(pixels)
            payload = encoded if use_zlib else pixels
            descriptor[codec_at] = 2 if use_zlib else 0
            struct.pack_into('<I', descriptor, size_at, len(payload))
            planes.extend(payload)

        for _ in range(resources):
            resource = take(48)
            metadata.extend(resource)
            frames, cycles = struct.unpack_from('<II', resource, 40)
            if version >= 7:
                metadata.extend(take(PROFILE_BYTES))
            for _ in range(frames):
                frame = bytearray(take(palette.FRAME_BYTES))
                width, height = struct.unpack_from('<HH', frame)
                sdf = [bytearray(take(8)) for _ in range(2)] if version == 9 else []
                append_plane(frame, 12, 9, width * height * 4)
                if frame[10] == 1:
                    append_plane(frame, 560, 564, width * height * 4)
                metadata.extend(frame)
                sdf_pixels = (width * 2 + 12) * (height * 2 + 12)
                for descriptor, length in zip(sdf, (sdf_pixels, sdf_pixels * 4)):
                    append_plane(descriptor, 0, 4, length)
                    metadata.extend(descriptor)
            for _ in range(cycles):
                count = take(4)
                slots, = struct.unpack('<I', count)
                metadata.extend(count)
                metadata.extend(take(slots * 4))

    if offset != len(raw):
        raise ValueError('trailing source shard bytes')
    compressed = zlib.compress(metadata, 9)
    return struct.pack('<8sIIII', b'IEECSZN\0', 10, scale, len(compressed), len(metadata)) + compressed + planes


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('output', type=Path)
    cli.add_argument('--probe', type=Path, help='Verify an existing build against the source shards')
    args = cli.parse_args()
    if args.probe:
        for family in FAMILIES:
            pairs = []
            for candidate in sorted((args.output / family).glob('*.v10')):
                pairs += [str(SOURCES / candidate.with_suffix('.registry').name), str(candidate.resolve())]
            if len(pairs) != 2 * FAMILIES[family][1]:
                raise ValueError(f'{family}: incomplete prototype')
            print(f'[{family}]', flush=True)
            subprocess.run([str(args.probe.resolve()), *pairs], check=True)
        return

    def build(job):
        family, ref, source = job
        previous = source.read_bytes()
        candidate = compact(previous)
        (args.output / family / source.with_suffix('.v10').name).write_bytes(candidate)
        return family, ref, len(previous), len(candidate)

    args.output.mkdir(parents=True)
    for family in FAMILIES:
        (args.output / family).mkdir()
    with ThreadPoolExecutor(12) as pool:
        selected = sorted(filter(None, pool.map(identify, SOURCES.glob('CreatureSprites-XN-*.registry'))))
        for family, (_, count) in FAMILIES.items():
            refs = [ref for name, ref, _ in selected if name == family]
            if len(refs) != count or len(set(refs)) != count:
                raise ValueError(f'{family}: incomplete or ambiguous input family ({len(refs)}/{count})')
        for result in pool.map(build, selected):
            print(*result, flush=True)


if __name__ == '__main__':
    main()
