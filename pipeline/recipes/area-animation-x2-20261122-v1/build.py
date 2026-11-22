"""Pack d'animations de zones en echelle reelle x2 (registre v4), sans toucher au jeu ni a la release.

Entrees (lecture seule) : frames x4 d'origine sauvegardees (iee-qa-backups/optim-all-zones-x2sim-20261122-v1/frames, SHA du recu verifies)
et registres v3 d'origine (pack tuile verifie). Sorties dans run/ :
  area-animation-pack/AreaAnimations-X4.zip  (stocke : pixels rognes/tuiles + masques)
  area-animation-pack/<ZONE>.index           (AAX4RUN1)
  areas/<ZONE>/AreaAnimations-X4.registry    (v4 = v3 + u32 d'echelle par ressource)
  manifest.json                              (empreintes, tailles)
Usage : python -B build.py [--scale 2] [--zones AR0602,AR0603] [--workers 12]
"""
import argparse
import hashlib
import importlib.util
import json
import struct
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from zlib import crc32

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUN = HERE / 'run'
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from workspace_paths import get_path  # noqa: E402

GAME = Path(get_path('bg2ee_game_root'))
SRC_BK = GAME / 'iee-qa-backups/optim-all-zones-x2sim-20261122-v1'
PACK = ROOT / 'pipeline/recipes/area-animation-tiles-20261121-v1/run/area-animations-tiled-test.zip'


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tiles = load('effect_tile_encoder', ROOT / 'effects/research/rgba-tiles-20261121-v1/build.py')
HEAD = struct.Struct('<8sQII')
ROW = struct.Struct('<6IQQ4I')
LOCAL = struct.Struct('<4s5H3I2H')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def v3_to_v4(registry, scale_for):
    """Retourne (registre v4, [(nom de frame, largeur logique, hauteur logique, echelle)])."""
    magic, version, scale, count, reserved = struct.unpack_from('<8s4I', registry)
    if magic != b'IEEAAX4\0' or version not in (2, 3) or scale != 4 or reserved:
        raise ValueError('registre v2 ou v3 attendu')
    out = bytearray(struct.pack('<8s4I', magic, 4, 4, count, 0))
    offset = 24
    frames = []
    for _ in range(count):
        raw_name, frame_count, cycle_count = struct.unpack_from('<8s2I', registry, offset)
        name = raw_name.rstrip(b'\0').decode('ascii')
        if version == 3:
            variant, = struct.unpack_from('<I', registry, offset + 16 + 20 + 12)
            block = registry[offset:offset + 16 + 20 + 16]
            offset += 16 + 20 + 16
        else:  # v2 : pas de bloc de position -> ressource non liee a une position, variante 0
            variant = 0
            block = registry[offset:offset + 16 + 20] + struct.pack('<4I', 0, 0, 0, 0)
            offset += 16 + 20
        resource_scale = scale_for(name)
        out += block + struct.pack('<I', resource_scale)
        stem = f'{name}-v{variant}' if variant else name
        for i in range(frame_count):
            w, h = struct.unpack_from('<2I', registry, offset)
            out += registry[offset:offset + 8]
            offset += 8
            frames.append((f'AAX4-{stem}-frame{i:03}.rgba', w, h, resource_scale))
        for _ in range(cycle_count):
            native, = struct.unpack_from('<I', registry, offset)
            segment = 4 + 4 * native
            out += registry[offset:offset + segment]
            offset += segment
            timed, = struct.unpack_from('<I', registry, offset)
            segment = 4 + 4 * timed
            out += registry[offset:offset + segment]
            offset += segment
    if offset != len(registry):
        raise ValueError('registre v3 : octets en trop')
    return bytes(out), frames


def downscale(raw, w, h, scale):
    """Frame x4 (w*4 x h*4) -> echelle `scale` (moyenne BOX par canal, RGB sous alpha 0 inclus)."""
    a = np.frombuffer(raw, np.uint8).reshape(h * 4, w * 4, 4)
    size = (w * scale, h * scale)
    channels = [np.asarray(Image.fromarray(a[..., c]).resize(size, Image.BOX)) for c in range(4)]
    return np.stack(channels, -1).astype(np.uint8).tobytes()


def encode(item):
    digest, raw, (width, height) = item
    image = np.frombuffer(raw, dtype='<u4').reshape(height, width)
    nonzero = image != 0
    yy = np.flatnonzero(nonzero.any(axis=1))
    xx = np.flatnonzero(nonzero.any(axis=0))
    if yy.size:
        x, y = int(xx[0]), int(yy[0])
        w, h = int(xx[-1]) + 1 - x, int(yy[-1]) + 1 - y
        pixels = image[y:y + h, x:x + w].tobytes()
    else:
        x = y = w = h = 0
        pixels = b''
    edge, bitmap, packed = tiles.encode_frame((pixels, h, w))
    return digest, (width, height, x, y, w, h), edge, bitmap, packed


def payload_offset(raw, info):
    raw.seek(info.header_offset)
    data = LOCAL.unpack(raw.read(LOCAL.size))
    name_bytes, extra_bytes = data[-2:]
    if data[0] != b'PK\x03\x04' or info.compress_type != 0 or raw.read(name_bytes).decode('ascii') != info.filename:
        raise ValueError(f'membre non stocke : {info.filename}')
    return raw.tell() + extra_bytes


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--scale', type=int, default=2)
    parser.add_argument('--zones', default='')
    parser.add_argument('--workers', type=int, default=12)
    args = parser.parse_args()
    if args.scale not in (2, 3):
        raise SystemExit('echelle 2 ou 3')
    RUN.mkdir(exist_ok=True)
    started = time.time()
    receipt = json.loads((SRC_BK / 'receipt.json').read_text())
    archive = zipfile.ZipFile(PACK)
    wanted = args.zones.split(',') if args.zones else None
    zones = [z for z in sorted(receipt['zones']) if not wanted or z in wanted]
    print('zones', len(zones), flush=True)
    registries, frames, need = {}, {}, {}

    def load_zone(zone):
        registry = archive.read(f'iee-assets/areas/{zone}/AreaAnimations-X4.registry')
        registry4, frame_list = v3_to_v4(registry, lambda _name: args.scale)
        out = []
        for name, w, h, _scale in frame_list:
            raw = (SRC_BK / 'frames' / zone / name).read_bytes()
            if len(raw) != w * h * 64:
                raise ValueError(f'{zone}/{name}: taille inattendue')
            if sha(raw) != receipt['zones'][zone]['frames'][name]['orig']:
                raise ValueError(f'{zone}/{name}: SHA different du recu')
            small = downscale(raw, w, h, args.scale)
            out.append((name, sha(small), small, (w * args.scale, h * args.scale)))
        return zone, registry4, out

    with ThreadPoolExecutor(args.workers) as pool:
        for zone, registry4, out in pool.map(load_zone, zones):
            registries[zone] = registry4
            frames[zone] = [(n, d) for n, d, _, _ in out]
            for _n, d, raw, dims in out:
                need.setdefault(d, (raw, dims))
    print('frames reduites uniques', len(need), f'{time.time() - started:.0f}s', flush=True)

    digests = sorted(need)
    encoded = {}
    with ThreadPoolExecutor(args.workers) as pool:
        for result in pool.map(encode, [(d, *need[d]) for d in digests]):
            encoded[result[0]] = result[1:]
    print('encodage rogne/tuile OK', f'{time.time() - started:.0f}s', flush=True)

    pack = RUN / 'area-animation-pack'
    pack.mkdir(exist_ok=True)
    zip_path = pack / 'AreaAnimations-X4.zip'
    if zip_path.exists():
        zip_path.unlink()
    masks = bytearray()
    mask_at = {}
    for d in digests:
        mask_at[d] = len(masks)
        masks += encoded[d][2]
    with zipfile.ZipFile(zip_path, 'x', zipfile.ZIP_STORED) as out_zip:
        out_zip.writestr('masks.bin', bytes(masks))
        for d in digests:
            out_zip.writestr(f'frames/{d}.rgba.packed', encoded[d][3])
    rows = {}
    with zip_path.open('rb') as raw, zipfile.ZipFile(zip_path) as in_zip:
        masks_offset = payload_offset(raw, in_zip.getinfo('masks.bin'))
        for d in digests:
            geometry, edge, bitmap, packed = encoded[d]
            info = in_zip.getinfo(f'frames/{d}.rgba.packed')
            rows[d] = ROW.pack(*geometry, payload_offset(raw, info), masks_offset + mask_at[d],
                               len(packed), info.CRC, crc32(bitmap), edge)
    size = zip_path.stat().st_size
    for zone in zones:
        registry4 = registries[zone]
        (RUN / 'areas' / zone).mkdir(parents=True, exist_ok=True)
        (RUN / 'areas' / zone / 'AreaAnimations-X4.registry').write_bytes(registry4)
        body = b''.join(rows[d] for _n, d in frames[zone])
        (pack / f'{zone}.index').write_bytes(HEAD.pack(b'AAX4RUN1', size, crc32(registry4), len(frames[zone])) + body)

    bad = 0
    with zipfile.ZipFile(zip_path) as in_zip:
        mask_blob = in_zip.read('masks.bin')
        for i, d in enumerate(digests):
            geometry, edge, bitmap, packed = encoded[d]
            pixels = in_zip.read(f'frames/{d}.rgba.packed')
            mask = mask_blob[mask_at[d]:mask_at[d] + len(bitmap)]
            if sha(tiles.decode_frame(pixels, mask, (i, *geometry, 0), edge)) != d:
                bad += 1
    if bad:
        raise SystemExit(f'{bad} frames restituees differentes')
    manifest = {
        'scale': args.scale, 'zones': len(zones), 'unique_frames': len(digests), 'zip_bytes': size,
        'x2_raw_bytes': sum(len(need[d][0]) for d in digests),
        'logical_frames': sum(len(v) for v in frames.values()),
        'zip_sha256': hashlib.sha256(zip_path.read_bytes()).hexdigest(),
    }
    (RUN / 'manifest.json').write_text(json.dumps(manifest, indent=1))
    print(json.dumps(manifest, indent=1))
    print(f'termine {time.time() - started:.0f}s')


if __name__ == '__main__':
    main()
