"""Build the AR2804 x2 seam trial from the installed Steam archive. Run from the repo root."""
import argparse
import importlib.util
import json
import struct
import zlib
from pathlib import Path

import numpy as np
import hashlib

def load_decoder():
    spec = importlib.util.spec_from_file_location('tile_decoder', 'effects/research/rgba-tiles-20261121-v1/build.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.decode_frame

def read_frames(game, base_index):
    pack = game / 'iee-assets/area-animation-pack'
    index = base_index.read_bytes()
    registry = (game / 'iee-assets/areas/AR2804/AreaAnimations-X4.registry').read_bytes()
    magic, archive_size, registry_crc, count = struct.unpack_from('<8sQII', index)
    assert magic == b'AAX4RUN1' and count == 42 and len(index) == 24 + count * 56
    assert zlib.crc32(registry) == registry_crc
    decode = load_decoder()
    with (pack / 'AreaAnimations-X4.zip').open('rb') as stream:
        assert stream.seek(0, 2) == archive_size
        for ordinal in range(count):
            w, h, x, y, tw, th, pixels_at, mask_at, size, pixel_crc, mask_crc, edge = struct.unpack_from('<6IQQ4I', index, 24 + ordinal * 56)
            stream.seek(pixels_at)
            pixels = stream.read(size)
            stream.seek(mask_at)
            tile_count = ((tw + edge - 1) // edge) * ((th + edge - 1) // edge) if edge else 0
            bits = stream.read((tile_count + 7) // 8)
            assert (zlib.crc32(pixels), zlib.crc32(bits)) == (pixel_crc, mask_crc)
            raw = decode(pixels, bits, (ordinal, w, h, x, y, tw, th, 0), edge)
            yield np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 4)

def game_root():
    config = json.loads(Path('config/workspace-paths.local.json').read_text(encoding='utf-8-sig'))
    return Path(config['paths']['bg2ee_game_root'])


SEAM_Y = 368
HALF_BAND = 16
EDGE_GUIDES = ((64, True), (173, False), (357, False))

def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)

def edge_displacement(reference):
    # A single spatial guide is shared by all phases, so the fixed outline stays stable.
    height, width = reference.shape[:2]
    band_rows = np.arange(SEAM_Y - HALF_BAND, SEAM_Y + HALF_BAND)
    feather = smoothstep(1 - np.abs(band_rows - (SEAM_Y - 0.5)) / HALF_BAND)
    axis = np.arange(width)
    displacement = np.zeros((len(band_rows), width), dtype=np.float64)
    offsets = np.arange(-12, 13)
    kernel = np.exp(-0.5 * (offsets / 4.0) ** 2)
    kernel /= kernel.sum()
    for x, starts in EDGE_GUIDES:
        edge_rows = reference[band_rows[0]-12:band_rows[-1]+13, x-12:x+13, 3].astype(float)
        solid = edge_rows >= 128
        crossing = solid[:, 1:] & ~solid[:, :-1] if starts else solid[:, :-1] & ~solid[:, 1:]
        assert np.all(crossing.sum(axis=1) == 1)
        columns = np.argmax(crossing, axis=1)
        y = np.arange(len(columns))
        low, high = edge_rows[y, columns], edge_rows[y, columns+1]
        contour = x - 12 + columns + (127.5 - low) / (high - low)
        current = contour[12:-12]
        shift = (np.convolve(contour, kernel, mode='valid') - current) * feather
        side_weight = smoothstep(1 - np.maximum(0, np.abs(axis - current[:, None]) - 5) / 12)
        displacement += shift[:, None] * side_weight
    return band_rows, displacement

def retouch(frame, rows, shift):
    band = frame[rows]
    sample_at = np.arange(frame.shape[1]) - shift
    left = np.floor(sample_at).astype(int)
    fraction = (sample_at - left)[:, :, None]
    left = np.clip(left, 0, frame.shape[1] - 1)
    right = np.minimum(left + 1, frame.shape[1] - 1)
    row = np.arange(len(rows))[:, None]
    result = frame.copy()
    result[rows] = np.rint(band[row, left] * (1 - fraction) + band[row, right] * fraction).astype(np.uint8)
    # Blend RGB across the join where the warped edge samples remain fully opaque.
    # The alpha contour above is already aligned, and is shared by the same warp.
    near_join = result[SEAM_Y-5:SEAM_Y+5].copy()
    for i, y in enumerate(range(SEAM_Y - 3, SEAM_Y + 3)):
        neighbours = near_join[i:i+5]
        window = (np.abs(shift[y - rows[0]]) > 0.1) & np.all(neighbours[:, :, 3] == 255, axis=0)
        blend = np.average(neighbours[:, :, :3], axis=0, weights=[1, 2, 3, 2, 1])
        weight = smoothstep(1 - abs(y - (SEAM_Y - 0.5)) / 3)
        result[y, window, :3] = np.rint(result[y, window, :3] * (1 - weight) + blend[window] * weight)
    return result

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def edges(frame, y):
    return np.flatnonzero(np.diff(np.r_[False, frame[y, :, 3] >= 128, False]))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-index', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    game = game_root()
    base_index = args.base_index or game / 'iee-assets/area-animation-pack/AR2804.index'
    source_index = base_index.read_bytes()
    source_registry = (game / 'iee-assets/areas/AR2804/AreaAnimations-X4.registry').read_bytes()
    assert sha(source_index) == 'a5411b5fe776c430ea4fbfd30b57e24340538715ffce1730b242a4feed11b135'
    assert sha(source_registry) == '988e6ec4e0be63941dcaf518b721c1fc388233d2a6289e903ff954568523db44'

    frames = list(read_frames(game, base_index))
    rows, shift = edge_displacement(frames[28])
    images = []
    for ordinal, source in enumerate(frames):
        resource = ('AM2805A', 'AM2805B', 'AM28ADD')[ordinal // 14]
        edited = retouch(source, rows, shift) if resource == 'AM28ADD' else source
        if resource == 'AM28ADD':
            before = edges(source, SEAM_Y) - edges(source, SEAM_Y - 1)
            after = edges(edited, SEAM_Y) - edges(edited, SEAM_Y - 1)
            assert np.max(np.abs(before)) == 6 and np.max(np.abs(after)) <= 1
            changed = np.any(edited != source, axis=2)
            assert not changed[:rows[0]].any() and not changed[rows[-1]+1:].any()
            assert np.all(shift[changed[rows]] != 0)
        images.append((f'AAX4-{resource}-frame{ordinal % 14:03d}.rgba', source, edited))

    payload_start = 24 + len(images) * 56
    archive_bytes = payload_start + sum(edited.nbytes for _, _, edited in images)
    if archive_bytes > 128 << 20:
        raise ValueError('Le pack groupé dépasse la taille maximale du moteur.')
    manifest = {
        'area': 'AR2804',
        'resource': 'AM28ADD',
        'scale': 2,
        'target_fps': 30,
        'seam_world_y': 368,
        'band_carrier_pixels': [int(rows[0]), int(rows[-1]+1)],
        'source_registry_sha256': sha(source_registry),
        'source_index_sha256': sha(source_index),
        'files': {},
    }
    offset = payload_start
    with args.output.open('xb') as archive:
        archive.write(struct.pack('<8sQII', b'AAX4GRP1', archive_bytes, zlib.crc32(source_registry), len(images)))
        for name, source, edited in images:
            height, width = edited.shape[:2]
            payload = edited.tobytes()
            archive.write(struct.pack('<6IQQ4I', width, height, 0, 0, width, height,
                                      offset, 0, len(payload), zlib.crc32(payload), 0, 0))
            manifest['files'][name] = {
                'source_sha256': sha(source.tobytes()),
                'sha256': sha(payload),
                'bytes': len(payload),
            }
            offset += len(payload)
        for _, _, edited in images:
            archive.write(edited.tobytes())
    blob = args.output.read_bytes()
    assert struct.unpack_from('<8sQII', blob) == (b'AAX4GRP1', len(blob), zlib.crc32(source_registry), len(images))
    for ordinal, (name, _, edited) in enumerate(images):
        width, height, x, y, tile_w, tile_h, start, mask, length, crc, mask_crc, edge = struct.unpack_from(
            '<6IQQ4I', blob, 24 + ordinal * 56,
        )
        assert (x, y, mask, mask_crc, edge) == (0, 0, 0, 0, 0)
        assert (height, width) == edited.shape[:2] and (tile_w, tile_h) == (width, height)
        payload = blob[start:start+length]
        assert start >= payload_start and zlib.crc32(payload) == crc
        assert sha(payload) == manifest['files'][name]['sha256']
    manifest['grouped'] = {'file': args.output.name, 'bytes': len(blob), 'sha256': sha(blob)}
    (args.output.parent / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print('42 frames ; 14 AM28ADD modifiees ; 28 identiques ; decrochement 6 -> 1 px x2.')

if __name__ == '__main__':
    main()
