"""Pack d'effets en echelle reelle x2 par ressource (registre v4), construit a partir du pack d'effets accepte x4.

Lecture seule des entrees (release-inputs/effects/accepted-shared-20261110-v1). Sorties dans run/ (ignore par Git) :
  set/      frames d'origine reduites (ou liens physiques vers les x4 conserves), registre v4, index de stockage, manifeste
  crop/     pack rogne (IEECROP2)            tiles/  pack tuile (IEETILE1)        final/  pack partage (IEETSHR1) = a installer
Reutilise les constructeurs existants (rgba-crop-full, rgba-tiles, rgba-tile-sharing) avec une validation de registre qui comprend v4.
Usage : python -B build.py [--run-dir PATH] [--threshold 0.95] [--limit-resources N] [--skip-final]
"""
import argparse
import hashlib
import importlib.util
import json
import os
import struct
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUN = HERE / 'run'
RESEARCH = HERE.parent
SRC = ROOT / 'releases/BG2-HD-Upscale/release-inputs/effects/accepted-shared-20261110-v1'
TOLERANCE = ROOT / 'docs/measurements/installer-size-20261122-v1/res_tol_fx.json'
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
import effect_storage  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha_hex(data):
    return hashlib.sha256(data).hexdigest()


def parse_registry(registry):
    """-> (version, [(resref, [(w, h)...])], scales[resource]) ; v1-v3 : echelle 4, v4 : table finale."""
    magic, version, scale, count, reserved = struct.unpack_from('<8sIIII', registry)
    if magic != b'IEEEFX4\0' or scale != 4 or reserved or version not in (1, 2, 3, 4):
        raise ValueError('registre d\'effets invalide')
    body_end = len(registry) - (4 * count if version == 4 else 0)
    scales = list(struct.unpack_from(f'<{count}I', registry, body_end)) if version == 4 else [4] * count
    offset, resources = 24, []
    for _ in range(count):
        ref = registry[offset:offset + 8].rstrip(b'\0').decode('ascii')
        nf, nc = struct.unpack_from('<II', registry, offset + 8)
        offset += 16
        dims = []
        for _ in range(nf):
            dims.append(struct.unpack_from('<II', registry, offset))
            offset += 8
        for _ in range(nc):
            n, = struct.unpack_from('<I', registry, offset)
            offset += 4 + 4 * n
        if version >= 2:
            phases, = struct.unpack_from('<I', registry, offset + 16)
            offset += 20 + 4 * nc * phases
        if version >= 3:
            n, = struct.unpack_from('<I', registry, offset)
            offset += 4
            for _ in range(n):
                _, length = struct.unpack_from('<II', registry, offset)
                offset += 8 + 4 * length
        resources.append((ref, dims))
    if offset != body_end:
        raise ValueError('registre d\'effets : octets en trop')
    return version, resources, scales


def validate_layout_v4(registry, frames):
    version, resources, scales = parse_registry(registry)
    logical = 0
    for (ref, dims), scale in zip(resources, scales, strict=True):
        for i, (w, h) in enumerate(dims):
            if logical >= len(frames):
                raise ValueError('Missing logical frames')
            f = frames[logical]
            logical += 1
            if (f['asset'] != f'EFX4-{ref}-frame{i:03d}.rgba' or f.get('logical_size_x1') != [w, h]
                    or f.get('physical_size_x4') != [w * scale, h * scale] or f['bytes'] != w * h * 4 * scale * scale):
                raise ValueError('Storage manifest frame traversal/dimensions differ from registry')
    if logical != len(frames):
        raise ValueError('Registry/logical frame inventory differs')


def downscale(raw, w, h, scale):
    a = np.frombuffer(raw, np.uint8).reshape(h * 4, w * 4, 4)
    size = (w * scale, h * scale)
    channels = [np.asarray(Image.fromarray(a[..., c]).resize(size, Image.BOX)) for c in range(4)]
    return np.stack(channels, -1).astype(np.uint8).tobytes()


def make_set(run, threshold, limit):
    out = run / 'set'
    out.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((SRC / 'manifest.json').read_bytes())
    registry = (SRC / 'EffectAnimations-X4.registry').read_bytes()
    effect_storage.validate_layout(registry, manifest['frames'])
    ids = effect_storage.read_map(SRC, manifest, registry)
    version, resources, _ = parse_registry(registry)
    assert version == 3
    tolerance = {r['resref']: r['ssim_x2'] for r in json.loads(TOLERANCE.read_bytes())}
    # frames logiques -> ressource ; groupes de ressources qui partagent une frame canonique (meme echelle obligatoire)
    owner, logical = {}, 0
    for index, (ref, dims) in enumerate(resources):
        for _ in dims:
            owner.setdefault(ids[logical], set()).add(index)
            logical += 1
    parent = list(range(len(resources)))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for members in owner.values():
        members = sorted(members)
        for other in members[1:]:
            parent[find(other)] = find(members[0])
    keep4 = {find(i) for i, (ref, _) in enumerate(resources) if tolerance.get(ref, 0) < threshold}
    scales = [4 if find(i) in keep4 else 2 for i in range(len(resources))]
    if limit:
        scales = [2 if i < limit and s == 2 else 4 for i, s in enumerate(scales)]
        # un groupe partiel doit rester coherent : tout groupe contenant un x4 est x4
        bad = {find(i) for i, s in enumerate(scales) if s == 4}
        scales = [4 if find(i) in bad else s for i, s in enumerate(scales)]
    print('ressources x2', scales.count(2), 'x4', scales.count(4), flush=True)
    registry4 = bytearray(registry)
    registry4[8:12] = struct.pack('<I', 4)
    registry4 += struct.pack(f'<{len(scales)}I', *scales)
    registry4 = bytes(registry4)
    frame_scale, logical = {}, 0
    for index, (ref, dims) in enumerate(resources):
        for _ in dims:
            frame_scale[logical] = scales[index]
            logical += 1
    # frames canoniques : meme echelle pour tous leurs alias (groupes coherents)
    canonical = sorted(set(ids))
    started = time.time()

    def work(i):
        f = manifest['frames'][i]
        scale = frame_scale[i]
        dest = out / f['asset']
        w, h = f['logical_size_x1']
        src = SRC / f['asset']
        if dest.exists():
            dest.unlink()
        if scale == 4:
            os.link(src, dest)
            return i, f['bytes'], f['sha256']
        raw = src.read_bytes()
        if len(raw) != f['bytes'] or sha_hex(raw).upper() != f['sha256'].upper():
            raise ValueError(f'frame source differente : {f["asset"]}')
        small = downscale(raw, w, h, scale)
        dest.write_bytes(small)
        return i, len(small), sha_hex(small).upper()
    new = {}
    with ThreadPoolExecutor(12) as pool:
        for n, (i, size, digest) in enumerate(pool.map(work, canonical), 1):
            new[i] = (size, digest)
            if n % 10000 == 0:
                print(f'{n}/{len(canonical)} frames {time.time() - started:.0f}s', flush=True)
    frames = []
    for i, f in enumerate(manifest['frames']):
        f2 = dict(f)
        scale = frame_scale[i]
        w, h = f['logical_size_x1']
        size, digest = new[ids[i]]
        f2['physical_size_x4'] = [w * scale, h * scale]
        f2['bytes'], f2['sha256'] = size, digest
        frames.append(f2)
        if ids[i] != i:  # alias : lien physique vers la frame canonique
            dest = out / f['asset']
            if dest.exists():
                dest.unlink()
            os.link(out / manifest['frames'][ids[i]]['asset'], dest)
    (out / 'EffectAnimations-X4.registry').write_bytes(registry4)
    storage = effect_storage.encode(registry4, ids)
    (out / effect_storage.NAME).write_bytes(storage)
    manifest2 = dict(manifest)
    manifest2.update(frames=frames, registry_version=4, registry_bytes=len(registry4),
                     registry_sha256=sha_hex(registry4).upper())
    manifest2['storage'] = dict(manifest['storage'], bytes=len(storage), sha256=sha_hex(storage).upper())
    (out / 'manifest.json').write_text(json.dumps(manifest2), encoding='utf-8')
    summary = {'scales': {'x2': scales.count(2), 'x4': scales.count(4)}, 'canonical_frames': len(canonical),
               'x4_bytes_before': sum(manifest['frames'][i]['bytes'] for i in canonical),
               'bytes_after': sum(new[i][0] for i in canonical), 'registry_bytes': len(registry4)}
    (run / 'set-summary.json').write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary, indent=1), flush=True)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-dir', type=Path, default=RUN)
    parser.add_argument('--threshold', type=float, default=0.95)
    parser.add_argument('--limit-resources', type=int, default=0)
    parser.add_argument('--skip-final', action='store_true')
    args = parser.parse_args()
    run = args.run_dir.resolve()
    run.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    effect_storage.validate_layout = validate_layout_v4
    setdir = run / 'set'
    if not (setdir / 'manifest.json').exists():
        make_set(run, args.threshold, args.limit_resources)
    print(f'ensemble prepare {time.time() - t0:.0f}s', flush=True)

    crop = load('rgba_crop', RESEARCH / 'rgba-crop-full-20261121-v1/build.py')
    crop.validate_layout = validate_layout_v4
    cropdir = run / 'crop'
    inputs = crop.selection('live', setdir)
    if not (cropdir / crop.INDEX).exists():
        crop.build(inputs, cropdir)
    crop_result = crop.verify(inputs, cropdir)
    (run / 'crop-results.json').write_text(json.dumps(crop_result, indent=2))
    print(f'pack rogne OK {time.time() - t0:.0f}s', flush=True)

    tiles = load('rgba_tiles', RESEARCH / 'rgba-tiles-20261121-v1/build.py')
    tiles.crop.validate_layout = validate_layout_v4
    proof = crop_result['files']
    known = tiles.load_inputs(cropdir, setdir, proof)
    tilesdir = run / 'tiles'
    if not (tilesdir / tiles.TILE_INDEX).exists():
        tiles.build(tilesdir, known[1], known[2], cropdir, proof)
    originals, rows, header = known
    tiled_result = tiles.verify(tilesdir, originals, rows, header, setdir, proof)
    (run / 'tiles-results.json').write_text(json.dumps(tiled_result, indent=2))
    print(f'pack tuile OK {time.time() - t0:.0f}s', flush=True)
    if args.skip_final:
        return

    sharing = load('rgba_sharing', RESEARCH / 'rgba-tile-sharing-20261121-v1/build.py')
    work, final = run / 'work', run / 'final'
    if final.exists():
        print('final deja present')
        return
    work.mkdir(exist_ok=True)
    out = run / 'final.partial'
    out.mkdir(exist_ok=True)
    sharing.plan(work, tilesdir, tiled_result, known)
    worker = RESEARCH / 'rgba-tile-sharing-20261121-v1/build-parallel/Release/effect_tile_sharing.exe'
    counts = work / 'counts.txt'
    subprocess.run([str(worker), 'build', str(setdir), str(tilesdir), str(work), str(out), str(counts)], check=True)
    for name in (*tiles.METADATA, tiles.TILE_INDEX):
        if name in tiled_result['files']:
            source = tilesdir / name
            if crop.file_hash(source) != tiled_result['files'][name]['sha256']:
                raise ValueError(f'metadonnees differentes : {name}')
            (out / name).write_bytes(source.read_bytes())
    out.rename(final)
    files = {p.name: p.stat().st_size for p in final.iterdir()}
    (run / 'final-files.json').write_text(json.dumps(files, indent=1))
    print(json.dumps(files, indent=1))
    print(f'termine {time.time() - t0:.0f}s')


if __name__ == '__main__':
    main()
