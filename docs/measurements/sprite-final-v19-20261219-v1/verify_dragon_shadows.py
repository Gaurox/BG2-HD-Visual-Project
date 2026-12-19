"""Compare the v19 C++ mask with an independent Python mask for all dragon poses."""

import argparse
import collections
import concurrent.futures
import csv
import ctypes
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[3]
REFERENCE = ROOT / 'docs/measurements/sprite-interior-shadow-audit-20261218-v1'
sys.path.insert(0, str(REFERENCE))
import audit as previous
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
import run_creature_sprite_x2 as registry

CATALOG_SHA = 'C2A3F9440FBC3BCF44254DED1226BE084E41B92E1EE4FCD97FF3A967364783D1'
IDS = {f'0x120{i}' for i in range(9)}
LIMIT = 300
runtime = None


def init(catalog_root, audit_dll, dragon_dll):
    global runtime
    previous.initialize(catalog_root, audit_dll)
    runtime = ctypes.CDLL(str(dragon_dll)).dragon_mask
    runtime.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    runtime.restype = ctypes.c_uint


def check(task):
    key, items, old = task
    resources = [previous.read_hd(item) for item in items]
    poses, mismatch = previous.pose_tuples(resources)
    assert len(poses) == int(old['poses']) and mismatch == 0, key
    result = dict(group=key, poses=len(poses), affected=0, large_poses=0, kept=0,
                  released=0, large_components=0, largest=0, examples=[])
    connectivity = np.ones((3, 3), bool)
    core_window = np.ones((7, 7), bool)
    for pose in poses:
        parts = [resource['frames'][index] for resource, index in zip(resources, pose, strict=True)]
        valid = [(x, y, indices) for x, y, indices in parts if indices.size]
        if not valid:
            continue
        left = min(x for x, _, _ in valid)
        top = min(y for _, y, _ in valid)
        right = max(x + indices.shape[1] for x, _, indices in valid)
        bottom = max(y + indices.shape[0] for _, y, indices in valid)
        classes = np.zeros((bottom - top, right - left), np.uint8)
        for x, y, indices in valid:
            dest = classes[y-top:y-top+indices.shape[0], x-left:x-left+indices.shape[1]]
            np.maximum(dest, np.minimum(indices, 2), out=dest)

        counts, mask = previous.analyze(classes, mask=True)
        output = np.empty_like(mask)
        preserved = runtime(classes.ctypes.data, classes.shape[1], classes.shape[0], output.ctypes.data)
        if not counts[1]:
            assert preserved == 0 and not output.any(), (key, pose)
            continue
        result['affected'] += 1
        result['largest'] = max(result['largest'], counts[3])
        result['kept'] += counts[1]
        if counts[3] < LIMIT:
            assert preserved == 0 and np.array_equal(mask, output), (key, pose)
            continue

        labels, count = ndi.label(mask, structure=connectivity)
        sizes = np.bincount(labels.ravel())
        candidates = np.flatnonzero(sizes[1:] >= LIMIT) + 1
        assert candidates.size > 0
        locations = ndi.find_objects(labels, max_label=count)
        expected = mask.copy()
        released = released_components = 0
        for component in candidates:
            location = locations[component - 1]
            island = labels[location] == component
            radius = float(ndi.distance_transform_edt(np.pad(island, 1)).max())
            area = int(sizes[component])
            core = int(ndi.binary_erosion(island, structure=core_window).sum())
            preserve = core >= 16
            result['examples'].append(dict(
                pose=pose, area=area, width=island.shape[1], height=island.shape[0],
                radius=round(radius, 2), core=core, preserve_shadow=preserve,
                bbox=[location[1].start+left, location[0].start+top,
                      location[1].stop+left, location[0].stop+top]))
            if preserve:
                expected[labels == component] = 0
                released += area
                released_components += 1
        assert preserved == released and np.array_equal(expected, output), (key, pose, preserved, released)
        result['released'] += released
        result['kept'] -= released
        result['large_poses'] += bool(released)
        result['large_components'] += released_components

    assert result['affected'] == int(old['affected_poses']), key
    assert result['largest'] == int(old['max_component_pixels']), key
    assert result['kept'] + result['released'] == int(old['total_interior_pixels']), key
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--catalog-root', type=Path, default=ROOT / 'releases/BG2-HD-Upscale/release-inputs/creature-sprites-30fps-20261219-v1')
    parser.add_argument('--audit-dll', type=Path, default=ROOT / '.work/sprite-interior-shadow-audit-20261218-v1/audit_native.dll')
    parser.add_argument('--dragon-dll', type=Path, default=ROOT / '.work/multipart-hd-fix-20261219-v19/dragon-audit.dll')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    catalog_root = args.catalog_root.resolve(strict=True)
    catalog = catalog_root / 'CreatureSprites-XN.catalog'
    assert hashlib.sha256(catalog.read_bytes()).hexdigest().upper() == CATALOG_SHA
    index = registry.read_sealed_catalog_index(catalog, CATALOG_SHA)

    old_hashes = collections.defaultdict(dict)
    with (REFERENCE / 'resources-hd.csv').open(encoding='utf-8-sig') as source:
        for row in csv.DictReader(source, delimiter=';'):
            for animation in row['animation_ids'].split(','):
                if animation in IDS:
                    old_hashes[animation][row['resref']] = row['sha256']
    groups = collections.defaultdict(list)
    for route in index['directory']:
        animation, ref = route['animation_id'], route['resref']
        if animation not in IDS:
            continue
        item = dict(index['shards'][route['shard_index']], resref=ref)
        item['registry'] = Path(item['registry']).name
        assert old_hashes[animation][ref] == item['sha256'], (animation, ref)
        group, part, _ = previous.group_identity(ref)
        groups[f'{animation}/{group}'].append((part, item))
    with (REFERENCE / 'spatial-groups.csv').open(encoding='utf-8-sig') as source:
        old = {row['group']: row for row in csv.DictReader(source, delimiter=';')
               if row['kind'] == 'hd' and row['animation_ids'] in IDS}
    assert set(old) == set(groups) and len(groups) == 567

    tasks = []
    for key, items in groups.items():
        items = sorted(items)
        assert [part for part, _ in items] == list(range(1, 10))
        row = old[key]
        assert row['cycle_mismatches'] == '0' and row['skipped_poses'] == '0'
        tasks.append((key, [item for _, item in items], row))

    args.out.mkdir(parents=True, exist_ok=False)
    output = args.out / 'pose-audit-verified.jsonl'
    init_args = (catalog_root, args.audit_dll.resolve(strict=True), args.dragon_dll.resolve(strict=True))
    with output.open('x', encoding='utf-8') as stream, concurrent.futures.ProcessPoolExecutor(
            max_workers=8, initializer=init, initargs=init_args) as pool:
        for number, result in enumerate(pool.map(check, tasks, chunksize=1), 1):
            stream.write(json.dumps(result) + '\n')
            if number % 15 == 0 or number == len(tasks):
                stream.flush()
                print(number, '/', len(tasks), flush=True)
    with output.open(encoding='utf-8') as source:
        rows = [json.loads(line) for line in source]
    keys = ('poses', 'affected', 'large_poses', 'kept', 'released', 'large_components')
    summary = {}
    for animation in sorted(IDS):
        selected = [row for row in rows if row['group'].startswith(animation + '/')]
        summary[animation] = dict(groups=len(selected), **{key: sum(row[key] for row in selected) for key in keys})
    (args.out / 'pose-summary.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
