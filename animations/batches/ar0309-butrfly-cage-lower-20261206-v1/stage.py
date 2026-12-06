"""Add a cage-bar mask for the lower BUTRFLY occurrence in Steam dev AR0309."""

import copy
import json
from pathlib import Path
import shutil
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

BATCH = Path(__file__).resolve().parent
ROOT = BATCH.parents[2]
UPPER = BATCH.parent / 'ar0309-butrfly-cage-20261206-v1'
sys.path.insert(0, str(UPPER))
from stage import REGISTRY, SIZE, get_path, masked_frame, must, sha

BUILD = ROOT / 'build' / BATCH.name
TARGET = (980, 381)

# Traced on the foreground rails, in the 768x768 view of the sprite footprint
# at logical (949,342). Leaves and shadows on the floor are behind the sprite.
FRONT_RAILS = (
    ((407, 0), (468, 0), (465, 82), (462, 135), (468, 184), (462, 231),
     (466, 290), (466, 365), (465, 430), (469, 489), (464, 544), (472, 614),
     (468, 686), (465, 768), (406, 768), (404, 702), (403, 648), (409, 596),
     (403, 541), (409, 483), (404, 440), (406, 368), (408, 304), (401, 254),
     (414, 206), (409, 164), (405, 104)),
    ((0, 159), (139, 152), (280, 146), (402, 137), (451, 123), (536, 99),
     (621, 70), (701, 42), (768, 21), (768, 73), (701, 98), (621, 126),
     (537, 153), (452, 180), (401, 190), (280, 194), (139, 201), (0, 206)),
    ((0, 537), (129, 531), (270, 523), (406, 509), (462, 494), (555, 465),
     (647, 434), (718, 410), (768, 396), (768, 446), (719, 460), (647, 485),
     (556, 516), (467, 545), (406, 560), (271, 573), (129, 580), (0, 584)),
)


def append_variant(registry):
    head = struct.unpack_from('<8s4I', registry)
    must(head == (b'IEEAAX4\0', 4, 4, 4, 0), 'Unexpected AR0309 registry header')
    offset = 24
    bindings = []
    variant = None
    timeline = None
    for _ in range(head[3]):
        start = offset
        ref, count, cycles = struct.unpack_from('<8sII', registry, start)
        binding = struct.unpack_from('<4I', registry, start + 36)
        name = ref.rstrip(b'\0').decode('ascii')
        bindings.append((name, binding))
        offset += 56 + 8 * count
        tables = []
        for _ in range(2 * cycles):
            entries, = struct.unpack_from('<I', registry, offset)
            table = struct.unpack_from(f'<{entries}I', registry, offset + 4)
            tables.append(table)
            offset += 4 + 4 * entries
        if name == 'BUTRFLY' and binding == (0, 0, 0, 0):
            must((count, cycles) == (36, 1) and tuple(map(len, tables)) == (18, 36)
                 and struct.unpack_from('<5I', registry, start + 16) == (1, 15, 1, 30, 1),
                 'Unexpected BUTRFLY cycle')
            variant = bytearray(registry[start:offset])
            struct.pack_into('<4I', variant, 36, 1, *TARGET, 2)
            timeline = tables[1]
    must(offset == len(registry) and bindings == [
        ('AM0309A', (1, 945, 763, 0)), ('BUTRFLY', (0, 0, 0, 0)),
        ('FIRE_4', (0, 0, 0, 0)), ('BUTRFLY', (1, 940, 335, 1)),
    ] and variant is not None, 'Unexpected AR0309 bindings')
    return registry[:16] + struct.pack('<I', head[3] + 1) + registry[20:] + variant, timeline


def main():
    assets = get_path('bg2ee_game_root', required=True) / 'iee-assets'
    source = assets / 'areas/AR0309'
    must(not (assets / 'area-animation-pack/AR0309.index').exists(), 'AR0309 is still indexed')
    upper = json.loads((UPPER / 'installation.json').read_text(encoding='utf-8-sig'))
    registry = (source / REGISTRY).read_bytes()
    must(sha(registry) == upper['registry_sha256'], 'The pack validated for the upper butterfly has changed')
    updated, timeline = append_variant(registry)
    source_manifest = (source / 'manifest.json').read_bytes()
    manifest = json.loads(source_manifest)
    original = [f for resource in manifest['resources'] for f in resource['frames']]
    must(len(original) == 122 and len({f['asset'] for f in original}) == 122, 'Unexpected frame inventory')
    for frame in original:
        raw = (source / frame['asset']).read_bytes()
        must(len(raw) == frame['bytes'] and sha(raw).lower() == frame['sha256'],
             f"Existing frame differs: {frame['asset']}")

    mask = Image.new('L', (768, 768))
    draw = ImageDraw.Draw(mask)
    for points in FRONT_RAILS:
        draw.polygon(points, fill=255)
    mask = mask.resize(SIZE, Image.Resampling.BOX)
    visibility = 255 - np.asarray(mask, dtype=np.uint16)
    unbound = next(r for r in manifest['resources'] if r['resref'] == 'BUTRFLY' and 'position' not in r)
    variant = copy.deepcopy(unbound)
    variant.update(position=list(TARGET), variant_index=2)
    frames = {}
    visible = {}
    for frame in variant['frames']:
        raw, fraction = masked_frame((source / frame['asset']).read_bytes(), visibility, 0)
        frame['asset'] = frame['asset'].replace('AAX4-BUTRFLY-', 'AAX4-BUTRFLY-v2-')
        frame['sha256'] = sha(raw).lower()
        frames[frame['asset']] = raw
        visible[frame['frame']] = fraction
    must(len(frames) == 36 and min(visible.values()) >= 0.30,
         'A lower butterfly phase is mostly hidden')

    target = BUILD / 'candidate'
    target.mkdir(parents=True, exist_ok=False)
    for frame in original:
        name = frame['asset']
        shutil.copyfile(source / name, target / name)
    for name, pixels in frames.items():
        (target / name).write_bytes(pixels)
    mask.save(BUILD / 'rails-mask-x2.png')
    manifest['resources'].append(variant)
    manifest.update(registry_sha256=sha(updated).lower(), registry_bytes=len(updated),
                    resource_count=5, frame_count=158,
                    raw_bytes=sum(f['bytes'] for resource in manifest['resources'] for f in resource['frames']))
    manifest['timed_resources'].append('BUTRFLY-v2')
    manifest['provenance']['dev_cage_mask_lower'] = BATCH.relative_to(ROOT).as_posix()
    (target / REGISTRY).write_bytes(updated)
    (target / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    report = {
        'state': 'candidate', 'area': 'AR0309', 'resref': 'BUTRFLY', 'bound_position': list(TARGET),
        'scale': 2, 'target_fps': 30, 'source_frames': len(original), 'bound_frames': len(frames),
        'visible_alpha_percent_by_phase': [round(100 * visible[i], 1) for i in timeline],
        'old_registry_sha256': sha(registry), 'old_manifest_sha256': sha(source_manifest),
        'registry_sha256': sha(updated), 'mask_sha256': sha(mask.tobytes()),
    }
    (BUILD / 'staging.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
