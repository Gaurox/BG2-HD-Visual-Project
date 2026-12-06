"""Splice the WEBENTD backings into a new shared tile pack, preserving other records."""
import hashlib
import json
import mmap
from pathlib import Path
import shutil
import struct
import sys

from derive import ART, BATCH, BUILD, REFS, ROOT, digest, get_path, load_module
import effect_storage

REGISTRY = 'EffectAnimations-X4.registry'
STORAGE = 'EffectStorage-X4.index'
CROPS = 'EffectCrops-X4.index'
TILES = 'EffectTiles-X4.index'
SHARED = 'EffectSharedTiles-X4.index'
PIXELS = 'EffectSharedTiles-X4.bin'
DICTIONARY = 'EffectSharedTiles-X4.dictionary.rgba'
MANIFEST = 'manifest.json'
FILES = (REGISTRY, STORAGE, CROPS, TILES, SHARED, PIXELS, DICTIONARY, MANIFEST)
CROP_HEADER = struct.Struct('<8sII32s32s')
CROP_RECORD = struct.Struct('<I6HQ')
TILE_HEADER = struct.Struct('<8sII32s')
TILE_RECORD = struct.Struct('<QIB3x')
SHARE_RECORD = struct.Struct('<QQII')


def must(condition, reason):
    if not condition:
        raise ValueError(reason)


def fingerprint(path):
    with path.open('rb') as handle:
        return {'sha256': hashlib.file_digest(handle, 'sha256').hexdigest().upper(),
                'bytes': path.stat().st_size}


def read_index(raw, header, record, count):
    end = header.size + count * record.size
    return list(record.iter_unpack(raw[header.size:end])), memoryview(raw)[end:]


def changed_frames(manifest, production, ids):
    rows = {r['frame']: r for r in production['frames']}
    selected = {i for i, f in enumerate(manifest['frames']) if f['resref'] in REFS}
    must(rows.keys() == selected, 'Unexpected selection in the texture patch')
    replacements = {}
    new_ids = list(ids)
    for i, physical in enumerate(ids):
        frame = manifest['frames'][i]
        if i not in selected:
            must(physical not in selected, f'External consumer of web frame {physical}')
            continue
        row = rows[i]
        must(physical in selected, f'Web frame {i} shares an external backing')
        must(frame['sha256'] == row['before_sha256'] and frame['asset'] == row['asset'],
             f'Installed source differs for {frame["asset"]}')
        raw = (ART / row['asset']).read_bytes()
        must(len(raw) == frame['bytes'] == row['bytes'] and digest(raw) == row['sha256'],
             f'Invalid new texture {row["asset"]}')
        if physical in replacements and replacements[physical] != raw:
            # Previously opaque keys could share straight and premultiplied bytes.
            # Their newly antialiased edges need one backing per encoding.
            physical = i
            new_ids[i] = i
        replacements[physical] = raw
        frame['source'] = (ART / row['asset']).relative_to(ROOT).as_posix()
        frame['source_pack'] = BATCH.relative_to(ROOT).as_posix()
        frame['sha256'] = row['sha256']
    return new_ids, replacements


def splice(source, target, manifest, ids, new_ids, replacements):
    registry = (source / REGISTRY).read_bytes()
    storage = (source / STORAGE).read_bytes()
    old_crop = (source / CROPS).read_bytes()
    old_tile = (source / TILES).read_bytes()
    old_share = (source / SHARED).read_bytes()
    count = len(set(ids))
    sh = lambda b: hashlib.sha256(b).digest()
    must(CROP_HEADER.unpack_from(old_crop) ==
         (b'IEECROP2', count, len(ids), sh(registry), sh(storage)), 'Bad source crop binding')
    must(TILE_HEADER.unpack_from(old_tile) ==
         (b'IEETILE1', count, len(ids), sh(old_crop)), 'Bad source tile binding')
    must(TILE_HEADER.unpack_from(old_share) ==
         (b'IEETSHR1', count, len(ids), sh(old_tile)), 'Bad source shared tile binding')
    crops, tail = read_index(old_crop, CROP_HEADER, CROP_RECORD, count)
    must(not tail and [c[0] for c in crops] == sorted(set(ids)), 'Bad source frame inventory')
    tiles, tile_masks = read_index(old_tile, TILE_HEADER, TILE_RECORD, count)
    shares, share_masks = read_index(old_share, TILE_HEADER, SHARE_RECORD, count)
    shares.append(((source / PIXELS).stat().st_size, len(share_masks), 0, 0))
    tiles.append((None, len(tile_masks), 0))

    next_storage = effect_storage.encode(registry, new_ids)
    next_count = len(set(new_ids))
    next_crops = bytearray(CROP_HEADER.pack(b'IEECROP2', next_count, len(ids), sh(registry), sh(next_storage)))
    next_tiles, next_shares = bytearray(), bytearray()
    next_tile_masks, next_share_masks = bytearray(), bytearray()
    crop_offset = tile_offset = 0
    unchanged_source, unchanged_written = hashlib.sha256(), hashlib.sha256()
    unchanged_ranges = []
    new_ranges = []
    positions = {record[0]: i for i, record in enumerate(crops)}
    with (source / PIXELS).open('rb') as original, (target / PIXELS).open('wb') as output:
        with mmap.mmap(original.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
            for frame in sorted(set(new_ids)):
                payload_offset = output.tell()
                if frame in replacements:
                    width, height = manifest['frames'][frame]['physical_size_x4']
                    replacement = replacements[frame]
                    must(len(replacement) == width * height * 4, 'Replacement geometry differs')
                    x = y = 0
                    w, h = width, height
                    edge = populated = shared_count = 0
                    tile_size = len(replacement)
                    output.write(replacement)
                    new_ranges.append((frame, payload_offset, len(replacement)))
                else:
                    i = positions[frame]
                    _, width, height, x, y, w, h, _ = crops[i]
                    offset, mask_offset, populated, shared_count = shares[i]
                    end, mask_end, _, _ = shares[i + 1]
                    raster_offset, tile_mask_offset, edge = tiles[i]
                    raster_end, tile_mask_end, _ = tiles[i + 1]
                    pixels = mapped[offset:end]
                    output.write(pixels)
                    unchanged_source.update(pixels)
                    unchanged_ranges.append((payload_offset, len(pixels)))
                    tile_size = 0 if raster_end is None else raster_end - raster_offset
                next_crops.extend(CROP_RECORD.pack(frame, width, height, x, y, w, h, crop_offset))
                next_tiles.extend(TILE_RECORD.pack(tile_offset, len(next_tile_masks), edge))
                next_shares.extend(SHARE_RECORD.pack(payload_offset, len(next_share_masks), populated, shared_count))
                crop_offset += w * h * 4
                tile_offset += tile_size
                if frame not in replacements:
                    next_tile_masks.extend(tile_masks[tile_mask_offset:tile_mask_end])
                    next_share_masks.extend(share_masks[mask_offset:mask_end])
    must(len(new_ranges) == len(replacements), 'A physical replacement was missed')
    with (target / PIXELS).open('rb') as output:
        with mmap.mmap(output.fileno(), 0, access=mmap.ACCESS_READ) as mapped:
            for offset, size in unchanged_ranges:
                unchanged_written.update(mapped[offset:offset + size])
            for frame, offset, size in new_ranges:
                must(mapped[offset:offset + size] == replacements[frame], f'Dense backing differs: {frame}')
    must(unchanged_source.digest() == unchanged_written.digest(), 'Untargeted pixel stream changed')
    (target / STORAGE).write_bytes(next_storage)
    manifest['storage'].update(sha256=digest(next_storage), bytes=len(next_storage),
                               physical_frame_count=next_count)
    (target / CROPS).write_bytes(next_crops)
    tile = (TILE_HEADER.pack(b'IEETILE1', next_count, len(ids), sh(next_crops)) + next_tiles + next_tile_masks)
    (target / TILES).write_bytes(tile)
    (target / SHARED).write_bytes(
        TILE_HEADER.pack(b'IEETSHR1', next_count, len(ids), sh(tile)) + next_shares + next_share_masks)
    return unchanged_written.hexdigest().upper()


def main():
    source = get_path('bg2ee_game_root', required=True) / 'iee-assets/effects'
    must({p.name for p in source.iterdir()} == set(FILES), 'Unexpected active pack inventory')
    target = BUILD / 'candidate'
    target.mkdir(exist_ok=False)
    production = json.loads((BATCH / 'production.json').read_bytes())
    raw = (source / MANIFEST).read_bytes()
    must(digest(raw) == production['base_manifest_sha256'], 'The installation changed since derivation')
    manifest = json.loads(raw)
    downscale = load_module('effect_x2', 'effects/research/rgba-x2-20261122-v1/build.py')
    effect_storage.validate_layout = downscale.validate_layout_v4
    ids = effect_storage.read_map(source, manifest)
    new_ids, replacements = changed_frames(manifest, production, ids)
    untouched = splice(source, target, manifest, ids, new_ids, replacements)
    for name in (REGISTRY, DICTIONARY):
        shutil.copyfile(source / name, target / name)
    (target / MANIFEST).write_text(json.dumps(manifest), encoding='utf-8')
    must(effect_storage.read_map(target, manifest) == new_ids, 'Revised physical ids differ')
    before = {name: fingerprint(source / name) for name in FILES}
    after = {name: fingerprint(target / name) for name in FILES}
    must(before[MANIFEST]['sha256'] == production['base_manifest_sha256'], 'Source changed during staging')
    for name in (REGISTRY, DICTIONARY):
        must(before[name] == after[name], f'Stable file changed: {name}')
    (BUILD / 'staging.json').write_text(json.dumps({
        'before': before, 'candidate': after, 'logical_frames': len(production['frames']),
        'physical_frames': len(replacements), 'untouched_stream_sha256': untouched,
    }, indent=2) + '\n', encoding='utf-8')
    print(f'{len(replacements)} physical replacements; all other compressed frame bytes verified')


if __name__ == '__main__':
    main()
