"""Hold the last WEBENTD pose through the handoff to the static native cycles."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'effects/batches/webentd-sdf-branches-20261206-v1'))
from stage import CROPS, DICTIONARY, FILES, MANIFEST, PIXELS, REGISTRY, SHARED, STORAGE, TILES
from stage import REFS, effect_storage, get_path, load_module, must

BUILD = ROOT / 'build/webentd-hold-final-pose-20261206-v1'


def sha(data):
    return hashlib.sha256(data).digest()


def fix_timeline(registry, manifest):
    data = bytearray(registry)
    resources = {resource['resref']: resource for resource in manifest['resources']
                 if resource['resref'] in REFS}
    count, = struct.unpack_from('<I', registry, 16)
    offset = 24
    edits = set()
    for _ in range(count):
        ref = registry[offset:offset + 8].rstrip(b'\0').decode('ascii')
        frames, cycles = struct.unpack_from('<II', registry, offset + 8)
        offset += 16 + 8 * frames
        native = []
        for _ in range(cycles):
            size, = struct.unpack_from('<I', registry, offset)
            offset += 4
            native.append(struct.unpack_from(f'<{size}I', registry, offset))
            offset += 4 * size
        native_fps, native_den, target_fps, target_den, phases = struct.unpack_from('<5I', registry, offset)
        offset += 20
        if ref in resources:
            timeline = resources[ref]['timeline']['timeline_frame_indices_by_cycle']
            opening = struct.unpack_from(f'<{phases}I', registry, offset)
            must((native_fps, native_den, target_fps, target_den, phases) == (15, 1, 30, 1, 12),
                 f'Unexpected timing for {ref}')
            must(native == [(0, 13, 15, 17, 19, 11), (11,), (11,)]
                 and list(opening) == timeline[0] and opening[-2:] == (11, 21),
                 f'Unexpected opening or handoff for {ref}')
            last_phase = offset + 4 * (phases - 1)
            struct.pack_into('<I', data, last_phase, native[0][-1])
            timeline[0][-1] = native[0][-1]
            edits.add(ref)
        offset += 4 * cycles * phases
        profiles, = struct.unpack_from('<I', registry, offset)
        offset += 4
        for _ in range(profiles):
            _, size = struct.unpack_from('<II', registry, offset)
            offset += 8 + 4 * size

    must(offset + 4 * count == len(registry) and edits == set(REFS),
         'Registry traversal or target inventory differs')
    must(sum(before != after for before, after in zip(registry, data, strict=True)) == len(REFS),
         'Unexpected registry edits')
    return bytes(data)


def rebind(raw, offset, old_hashes, new_hashes):
    old_binding = b''.join(old_hashes)
    end = offset + len(old_binding)
    must(raw[offset:end] == old_binding, 'Source index binding differs')
    return raw[:offset] + b''.join(new_hashes) + raw[end:]


def main():
    source = get_path('bg2ee_game_root', required=True) / 'iee-assets/effects'
    target = BUILD / 'candidate'
    must({p.name for p in source.iterdir()} == set(FILES), 'Unexpected active pack inventory')
    raw_manifest = (source / MANIFEST).read_bytes()
    manifest = json.loads(raw_manifest)
    raw = {name: (source / name).read_bytes() for name in (REGISTRY, STORAGE, CROPS, TILES, SHARED)}
    must(sha(raw[REGISTRY]).hex().upper() == manifest['registry_sha256'], 'Registry hash differs')
    x2 = load_module('effect_x2', 'effects/research/rgba-x2-20261122-v1/build.py')
    must(x2.parse_registry(raw[REGISTRY])[0] == 4, 'Expected a version 4 registry')
    effect_storage.validate_layout = x2.validate_layout_v4
    ids = effect_storage.read_map(source, manifest, raw[REGISTRY])

    registry = fix_timeline(raw[REGISTRY], manifest)
    storage = effect_storage.encode(registry, ids)
    crops = rebind(raw[CROPS], 16, [sha(raw[REGISTRY]), sha(raw[STORAGE])], [sha(registry), sha(storage)])
    tiles = rebind(raw[TILES], 16, [sha(raw[CROPS])], [sha(crops)])
    shared = rebind(raw[SHARED], 16, [sha(raw[TILES])], [sha(tiles)])
    manifest['registry_sha256'] = sha(registry).hex().upper()
    manifest['storage']['sha256'] = sha(storage).hex().upper()

    target.mkdir(parents=True, exist_ok=False)
    for name, data in zip(raw, (registry, storage, crops, tiles, shared), strict=True):
        (target / name).write_bytes(data)
    for name in (PIXELS, DICTIONARY):
        shutil.copyfile(source / name, target / name)
    (target / MANIFEST).write_text(json.dumps(manifest), encoding='utf-8')
    must(effect_storage.read_map(target, manifest) == ids, 'Physical frame map changed')
    (BUILD / 'base-manifest.sha256').write_text(sha(raw_manifest).hex().upper() + '\n', encoding='ascii')

    rows = []
    for ref, height in [('WEBENTD', 56), ('Y31N096', 56), ('WEBENTH', 47), ('Y31N097', 47)]:
        opening = [0, 12, 13, 14, 15, 16, 17, 18, 19, 20, 11, 11 if ref in REFS else 21]
        for phase, backing in enumerate(opening):
            slot = phase // 2
            rows.append(f'{ref} {slot} 45 {height} {phase} 0 {opening[slot * 2]} {backing} 0')
        if ref in REFS:
            for cycle in (1, 2):
                for phase in (0, 1):
                    rows.append(f'{ref} 0 45 {height} {phase} {cycle} 11 11 0')
    (BUILD / 'web-phase-contracts.tsv').write_text('\n'.join(rows) + '\n', encoding='ascii')
    print(f'{len(rows)} phase contracts; amended {", ".join(REFS)} cycle 0 phase 11 from 21 to 11')


if __name__ == '__main__':
    main()
