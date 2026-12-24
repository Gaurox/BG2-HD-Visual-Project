"""Freeze the validated AR2300 cascades (component 3039) as release inputs.

Reads the pack and BAMs installed on Steam dev, pinned by the installation receipts of both runs.
The runtime ignores a .grouped file over 128 MiB (AAX4GRP1, kMaxGroupedBytes) and the raw pack is 214 MiB:
the custom frames are stored as 8 px blocks, after clearing the invisible colour more than MARGIN px away
from any visible pixel. Visible pixels and their MARGIN px surroundings are unchanged. Run with a Python that
has cv2 and numpy (ComfyUI python_embeded).
"""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import sys
import zlib

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from workspace_paths import get_path

GAME = get_path('bg2ee_game_root')
ZONE = GAME / 'iee-assets/areas/AR2300'
RUNS = [ROOT / 'maps/AR2300/runs' / name for name in ('ar2300-fall1-video-20261224-v2', 'ar2300-fall2-video-20261224-v2')]
QA = [ROOT / 'maps/AR2300/qa' / f'{run.name}.json' for run in RUNS]
OUT = ROOT / 'releases/BG2-HD-Upscale/release-inputs/ar2300-cascades-20261224-v1'
CANDIDATE = ROOT / 'releases/BG2-HD-Upscale/manifests/ar2300-cascades-release-candidate.json'
CUSTOM, EDGE, MARGIN, LIMIT = ('FALL1A', 'FALL1B', 'FALL2'), 8, 4, 128 << 20
HEADER, ROW = struct.Struct('<8sQII'), struct.Struct('<6IQQ4I')


def must(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(a):
    """Packed row-major pixels of the active blocks, and their bitmap."""
    h, w = a.shape[:2]
    near = cv2.dilate((a[..., 3] > 0).astype(np.uint8), np.ones((2 * MARGIN + 1,) * 2, np.uint8)) > 0
    a = a * near[..., None]
    rows, columns = -(-h // EDGE), -(-w // EDGE)
    active = np.zeros((rows, columns), bool)
    for y in range(rows):
        for x in range(columns):
            active[y, x] = a[y * EDGE:(y + 1) * EDGE, x * EDGE:(x + 1) * EDGE].any()
    keep = np.repeat(np.repeat(active, EDGE, 0), EDGE, 1)[:h, :w]
    return a, a[keep].tobytes(), np.packbits(active.ravel(), bitorder='little').tobytes()


def main():
    receipts = [json.loads((run / 'installation.json').read_bytes()) for run in RUNS]
    must(all(json.loads(path.read_bytes())['result'] == 'validated' for path in QA), 'missing QA')
    registry = (ZONE / 'AreaAnimations-X4.registry').read_bytes()
    must(sha(registry) == receipts[1]['registry_sha256'], 'installed registry is not the validated one')
    manifest = json.loads((ZONE / 'manifest.json').read_bytes())
    pins = {f['asset']: f['sha256'] for r in json.loads(
        (ROOT / 'build' / RUNS[1].name / 'pack/manifest.json').read_bytes())['resources'] for f in r['frames']}
    OUT.mkdir(parents=True, exist_ok=False)
    frames = [(r['resref'], f) for r in manifest['resources'] for f in r['frames']]
    start, payload, table, known = HEADER.size + ROW.size * len(frames), bytearray(), bytearray(), {}

    def store(data):
        key = sha(data)
        if key not in known:
            known[key] = start + len(payload)
            payload.extend(data)
        return known[key]

    for resref, f in frames:
        w, h = (2 * v for v in f['logical_size_x1'])
        raw = (ZONE / f['asset']).read_bytes()
        must(sha(raw) == f['sha256'] == pins[f['asset']] and len(raw) == w * h * 4, f['asset'])
        edge, mask, data = 0, b'', raw
        if resref in CUSTOM:
            clean, data, mask = encode(np.frombuffer(raw, np.uint8).reshape(h, w, 4))
            edge, raw = EDGE, clean.tobytes()
            f.update(sha256=sha(raw))
        f.pop('physical_size_x4', None)
        f.update(physical_size_x2=[w, h], bytes=w * h * 4)
        table.extend(ROW.pack(w, h, 0, 0, w, h, store(data), store(mask) if mask else 0, len(data),
                              zlib.crc32(data), zlib.crc32(mask), edge))
    total = start + len(payload)
    must(total <= LIMIT, f'{total} bytes: over the runtime limit of a grouped archive')
    manifest['provenance']['release_storage'] = (f'{", ".join(CUSTOM)}: colour under zero alpha cleared beyond '
                                                 f'{MARGIN} px of visible pixels, {EDGE} px sparse blocks')
    (OUT / 'AR2300.grouped').write_bytes(HEADER.pack(b'AAX4GRP1', total, zlib.crc32(registry), len(frames)) + table + payload)
    (OUT / 'AreaAnimations-X4.registry').write_bytes(registry)
    (OUT / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8', newline='\n')
    for receipt in receipts:
        for name, digest in receipt['bams'].items():
            must(sha((GAME / 'override' / name).read_bytes()) == digest, name)
            shutil.copyfile(GAME / 'override' / name, OUT / name)
    where = {'AR2300.grouped': 'iee-assets/area-animation-pack/', 'AreaAnimations-X4.registry': 'iee-assets/areas/AR2300/',
             'manifest.json': 'iee-assets/areas/AR2300/'}
    files = {where.get(p.name, 'override/') + p.name: dict(path=p.relative_to(ROOT).as_posix(), bytes=p.stat().st_size,
             sha256=sha(p.read_bytes()).upper()) for p in sorted(OUT.iterdir())}
    CANDIDATE.write_text(json.dumps(dict(
        schema_version=1, area='AR2300', selection='user-accepted', target='next-release',
        integration_status='projection-ready', parent=dict(version='1.0.0', revision='r6'), component_id=3039,
        component_label='animation-ar2300', payload_group='animation-ar2300',
        qa=[p.relative_to(ROOT).as_posix() for p in QA], production=[r.relative_to(ROOT).as_posix() for r in RUNS],
        builder='releases/BG2-HD-Upscale/tools/build_ar2300_cascades.py',
        projector='releases/BG2-HD-Upscale/tools/project_ar2300_cascades.py',
        test='releases/BG2-HD-Upscale/tests/test_ar2300_cascades.py',
        runtime=dict(format='AAX4GRP1', scale=2, frames=len(frames), grouped_limit_bytes=LIMIT, custom=list(CUSTOM),
                     hidden=['FALLA1', 'FALLA2']), files=files), indent=2) + '\n', encoding='utf-8', newline='\n')
    print(f'{total / 2**20:.1f} MiB of {LIMIT >> 20}, {len(frames)} frames, {len(files)} files')


if __name__ == '__main__':
    main()
