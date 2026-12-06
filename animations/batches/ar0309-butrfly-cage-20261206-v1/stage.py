"""Build an occurrence-bound cage-bar mask from the installed x2 butterfly pack."""

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import struct
import sys
from zlib import crc32

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from workspace_paths import get_path

BATCH = Path(__file__).resolve().parent
BUILD = ROOT / 'build' / BATCH.name
TARGET = (940, 335)
CENTRE = (31, 39)
ORIGIN = (TARGET[0] - CENTRE[0], TARGET[1] - CENTRE[1])
SIZE = (128, 128)
REGISTRY = 'AreaAnimations-X4.registry'
HEAD = struct.Struct('<8sQII')
ROW = struct.Struct('<6IQQ4I')
# Move the two fully hidden phases 1.5 logical pixels to the left of the post.
# The neighbouring phases ease in and out by half a logical pixel.
PHASE_LEFT_X2 = {0: 1, 1: 1, 32: 1, 33: 1, 34: 3, 35: 3}

# Traced on the x4 map plate using a 768x768 view of the 64x64 logical frame.
FRONT_RAILS = (
    ((371, 0), (437, 0), (425, 93), (412, 153), (422, 214), (417, 290),
     (422, 345), (407, 420), (408, 495), (414, 544), (408, 610), (409, 678),
     (399, 743), (367, 746), (353, 687), (357, 613), (354, 550), (358, 478),
     (356, 421), (363, 376), (365, 320), (371, 262), (365, 197), (368, 117)),
    ((0, 262), (92, 281), (177, 298), (259, 313), (340, 327), (396, 334),
     (479, 330), (562, 322), (645, 315), (767, 311), (767, 355), (640, 359),
     (562, 367), (482, 371), (397, 377), (336, 368), (257, 353), (175, 335),
     (91, 318), (0, 302)),
    ((0, 642), (96, 657), (181, 674), (248, 691), (319, 706), (387, 718),
     (475, 711), (592, 706), (679, 701), (767, 696), (767, 735), (680, 738),
     (592, 743), (472, 754), (381, 767), (317, 747), (247, 731), (182, 711),
     (95, 694), (0, 681)),
)


def must(test, message):
    if not test:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def registry_variant(data):
    magic, version, scale, count, reserved = struct.unpack_from('<8s4I', data)
    must((magic, version, scale, count, reserved) == (b'IEEAAX4\0', 4, 4, 3, 0),
         'Unexpected AR0309 registry header')
    offset = 24
    names = []
    counts = []
    variant = None
    timed = None
    for _ in range(count):
        begin = offset
        ref, frames, cycles = struct.unpack_from('<8sII', data, offset)
        name = ref.rstrip(b'\0').decode('ascii')
        names.append(name)
        counts.append(frames)
        offset += 56 + 8 * frames
        indexes = []
        for _ in range(2 * cycles):
            entries, = struct.unpack_from('<I', data, offset)
            indexes.append(struct.unpack_from(f'<{entries}I', data, offset + 4))
            offset += 4 + 4 * entries
        if name == 'BUTRFLY':
            must((frames, cycles) == (36, 1)
                 and struct.unpack_from('<10I', data, begin + 16) == (1, 15, 1, 30, 1, 0, 0, 0, 0, 2)
                 and tuple(map(len, indexes)) == (18, 36), 'Unexpected BUTRFLY playback or binding')
            variant = bytearray(data[begin:offset])
            struct.pack_into('<4I', variant, 36, 1, *TARGET, 1)
            timed = indexes[1]
    must(offset == len(data) and names == ['AM0309A', 'BUTRFLY', 'FIRE_4']
         and counts == [36, 36, 14] and variant is not None, 'Unexpected AR0309 resource inventory')
    return data[:16] + struct.pack('<I', count + 1) + data[20:] + variant, timed


def rails_mask():
    coverage = Image.new('L', (768, 768))
    draw = ImageDraw.Draw(coverage)
    for points in FRONT_RAILS:
        draw.polygon(points, fill=255)
    return coverage.resize(SIZE, Image.Resampling.BOX)


def read_frames(registry, index_path, archive_path):
    path = ROOT / 'effects/research/rgba-tiles-20261121-v1/build.py'
    spec = importlib.util.spec_from_file_location('area_tile_decoder', path)
    tiles = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(tiles)
    index = index_path.read_bytes()
    must(HEAD.unpack_from(index) == (b'AAX4RUN1', archive_path.stat().st_size, crc32(registry), 86),
         'Installed AR0309 index does not match the registry and archive')
    with archive_path.open('rb') as archive:
        for i, row in enumerate(ROW.iter_unpack(index[HEAD.size:])):
            width, height, x, y, w, h, po, mo, size, pixel_crc, mask_crc, edge = row
            archive.seek(po)
            pixels = archive.read(size)
            archive.seek(mo)
            mask_size = (((h + edge - 1) // edge) * ((w + edge - 1) // edge) + 7) // 8 if edge else 0
            mask = archive.read(mask_size)
            must(crc32(pixels) == pixel_crc and crc32(mask) == mask_crc, f'AR0309 frame CRC differs: {i}')
            yield tiles.decode_frame(pixels, mask, (i, width, height, x, y, w, h, po), edge)


def masked_frame(raw, visibility, left):
    frame = np.frombuffer(raw, np.uint8).reshape(128, 128, 4)
    if left:
        must(not frame[:, :left, 3].any(), 'Local flight adjustment would crop the sprite')
        shifted = np.zeros_like(frame)
        shifted[:, :-left] = frame[:, left:]
        frame = shifted
    result = frame.copy()
    result[:, :, 3] = (frame[:, :, 3].astype(np.uint16) * visibility + 127) // 255
    result[result[:, :, 3] == 0] = 0
    before = int(frame[:, :, 3].sum())
    after = int(result[:, :, 3].sum())
    must(before and after and np.all(result[:, :, 3][visibility == 0] == 0),
         'A butterfly phase is either completely hidden or paints over an opaque rail')
    return result.tobytes(), after / before


def main():
    game = get_path('bg2ee_game_root', required=True)
    active = game / 'iee-assets/areas/AR0309'
    archive = game / 'iee-assets/area-animation-pack'
    registry = (active / REGISTRY).read_bytes()
    index = archive / 'AR0309.index'
    revised, timeline = registry_variant(registry)
    source_manifest = (active / 'manifest.json').read_bytes()
    manifest = json.loads(source_manifest)
    mask = rails_mask()
    visibility = 255 - np.asarray(mask, dtype=np.uint16)
    raws = list(read_frames(registry, index, archive / 'AreaAnimations-X4.zip'))
    must(len(raws) == 86, 'Unexpected frame inventory')
    adjusted = {i: masked_frame(raws[36 + i], visibility, PHASE_LEFT_X2.get(phase, 0))
                for phase, i in enumerate(timeline)}
    must(len(adjusted) == 36 and min(fraction for _, fraction in adjusted.values()) >= 0.30,
         'A phase is still too heavily covered by the rails')
    target = BUILD / 'candidate'
    target.mkdir(exist_ok=False)
    mask.save(BUILD / 'rails-mask-x2.png')
    butterfly = next(r for r in manifest['resources'] if r['resref'] == 'BUTRFLY')
    bound = copy.deepcopy(butterfly)
    bound.update(position=list(TARGET), variant_index=1)
    manifest['resources'].append(bound)
    remaining = []
    offset = 0
    for resource in manifest['resources']:
        for frame in resource['frames']:
            bound_frame = resource is bound
            asset = frame['asset']
            if bound_frame:
                asset = asset.replace('AAX4-BUTRFLY-', 'AAX4-BUTRFLY-v1-')
                raw, fraction = adjusted[frame['frame']]
                remaining.append(fraction)
            else:
                raw = raws[offset]
                offset += 1
            width, height = frame['logical_size_x1']
            must(len(raw) == width * height * 16, f'Physical dimensions differ: {asset}')
            frame.update(asset=asset, bytes=len(raw), sha256=sha(raw).lower(),
                         physical_size_x2=[width * 2, height * 2])
            frame.pop('physical_size_x4', None)
            (target / asset).write_bytes(raw)
        resource['scale'] = 2
    must(len(remaining) == 36 and offset == 86, 'Unexpected frame totals')
    manifest.update(registry_version=4, registry_sha256=sha(revised).lower(),
                    registry_bytes=len(revised), resource_count=4, frame_count=122,
                    raw_bytes=sum(f['bytes'] for r in manifest['resources'] for f in r['frames']),
                    timed_resources=['AM0309A', 'BUTRFLY', 'BUTRFLY-v1'])
    manifest['runtime_contract']['registry_version'] = 4
    manifest['provenance']['dev_cage_mask'] = BATCH.relative_to(ROOT).as_posix()
    (target / REGISTRY).write_bytes(revised)
    (target / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    report = {
        'state': 'candidate', 'area': 'AR0309', 'resref': 'BUTRFLY', 'bound_position': list(TARGET),
        'frame_origin': list(ORIGIN), 'scale': 2, 'target_fps': 30, 'source_frames': offset,
        'bound_frames': len(remaining), 'visible_alpha_percent_by_phase':
            [round(100 * remaining[i], 1) for i in timeline],
        'left_offset_x2_by_phase': PHASE_LEFT_X2,
        'old_registry_sha256': sha(registry), 'old_index_sha256': sha(index.read_bytes()),
        'old_manifest_sha256': sha(source_manifest), 'registry_sha256': sha(revised),
        'mask_sha256': sha(mask.tobytes()),
    }
    (BUILD / 'staging.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
