"""Rebuild WEBENTD coverage before interpolation, on the dev pack's x2 grid."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from skimage.morphology import skeletonize

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from workspace_paths import get_path

BATCH = Path(__file__).resolve().parent
BUILD = ROOT / 'build/webentd-sdf-branches-20261206-v1'
ART = BATCH / 'frames'
REFS = ('WEBENTD', 'Y31N096')
FG = np.ones((3, 3), np.uint8)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(pixels):
    return hashlib.sha256(pixels).hexdigest().upper()


def holes(mask):
    return ndi.label(ndi.binary_fill_holes(mask) & ~mask)


def topology_matches(original, result):
    if ndi.label(original, FG)[1] != ndi.label(result, FG)[1]:
        return False
    before, before_count = holes(original)
    after, after_count = holes(result)
    if before_count != after_count:
        return False
    pairs = [set(np.unique(after[before == label])) - {0} for label in range(1, before_count + 1)]
    return all(len(pair) == 1 for pair in pairs) and len(set().union(*pairs)) == before_count


def smooth_key(alpha, sdf):
    mask = alpha >= 128
    assert set(np.unique(alpha)) == {0, 255}
    skeleton = skeletonize(mask)
    indices = np.where(mask, 3, 0).astype(np.uint8)
    indices[skeleton] = 2
    field, _ = sdf.reconstruct(indices)
    quantized = np.clip(np.rint(field * 16), -64, 63)
    quantized[(quantized == 0) & (field > 0)] = 1
    quantized[(quantized == 0) & (field < 0)] = -1
    coverage = np.rint(sdf.sdf_alpha(quantized / 16, zoom=1, samples=8)[6:-6, 6:-6] * 255).astype(np.uint8)
    guard = 'skeleton'
    if not topology_matches(mask, coverage >= 128):
        guard = 'field'
        sign = field[6:-6, 6:-6] > 0
        coverage[sign] = np.maximum(coverage[sign], 128)
        coverage[~sign] = np.minimum(coverage[~sign], 127)
    if not topology_matches(mask, coverage >= 128):
        guard = 'native'
        coverage[mask] = np.maximum(coverage[mask], 128)
        coverage[~mask] = np.minimum(coverage[~mask], 127)
    assert np.all(coverage[skeleton] >= 128)
    assert topology_matches(mask, coverage >= 128)
    return coverage, {'holes': holes(mask)[1], 'skeleton_pixels': int(skeleton.sum()), 'guard': guard}


def active_pixels(frame, downscale):
    for path in (downscale.SRC / frame['asset'], ROOT / frame['source']):
        if path.is_file():
            candidate = downscale.downscale(path.read_bytes(), *frame['logical_size_x1'], 2)
            if digest(candidate) == frame['sha256']:
                width, height = frame['physical_size_x4']
                return np.frombuffer(candidate, np.uint8).reshape(height, width, 4)
    raise ValueError(f"No source matching the installed frame {frame['asset']}")


def recolor_coverage(original, coverage, encoding):
    previous_alpha = original[:, :, 3]
    previous = previous_alpha > 0
    result = original.copy()
    result[:, :, 3] = coverage
    nearest = ndi.distance_transform_edt(~previous, return_distances=False, return_indices=True)
    added = (coverage > 0) & ~previous
    y, x = nearest
    if encoding == 'straight':
        result[added, :3] = original[y[added], x[added], :3]
        assert np.array_equal(result[previous & (coverage > 0), :3], original[previous & (coverage > 0), :3])
    else:
        assert encoding == 'premultiplied'
        covered = coverage > 0
        ratio = coverage[covered].astype(np.float32) / previous_alpha[y[covered], x[covered]]
        result[covered, :3] = np.minimum(
            np.rint(original[y[covered], x[covered], :3] * ratio[:, None]),
            coverage[covered, None],
        ).astype(np.uint8)
    result[coverage == 0] = 0
    return result


def mix(left, right, fraction):
    return np.rint(left.astype(np.float32) * (1 - fraction) + right.astype(np.float32) * fraction).astype(np.uint8)


def main():
    game = get_path('bg2ee_game_root', required=True)
    active = game / 'iee-assets/effects'
    manifest_raw = (active / 'manifest.json').read_bytes()
    manifest = json.loads(manifest_raw)
    resources = {r['resref']: r for r in manifest['resources'] if r['resref'] in REFS}
    original_rows = {(f['resref'], f['resource_frame']): f for f in manifest['frames'] if f['resref'] in REFS}
    downscale = load_module('effect_x2', 'effects/research/rgba-x2-20261122-v1/build.py')
    sdf = load_module('ankheg_sdf', 'docs/measurements/q3m-ankheg-sdf-offline-x2-20261004-v1/sdf_trial.py')
    interpolation = ROOT / ('effects/ressources/WEBENTD/runs/'
                           'webentd-p01-apollo30-retimed-20261018-v1/02-interpolation/manifest.json')
    production = {(f['mode'], f['phase']): f for f in json.loads(interpolation.read_bytes())['frames']
                  if f['cycle'] == 0}
    assert set(resources) == set(REFS) and len(original_rows) == 44
    originals = {key: active_pixels(f, downscale) for key, f in original_rows.items()}
    timeline = resources['Y31N096']['timeline']
    keys = timeline['native_frame_indices_by_cycle'][0]
    loop = timeline['timeline_frame_indices_by_cycle'][0]
    assert len(keys) == 6 and len(loop) == 12
    original_keys = [originals['Y31N096', i][:, :, 3] for i in keys]
    masks, reports = zip(*(smooth_key(alpha, sdf) for alpha in original_keys), strict=True)
    once = tuple(range(12))
    sources = {}
    for mode, table in (('once', once), ('loop', loop)):
        for phase, backing in enumerate(table):
            entry = production[mode, phase]
            left, right = entry['temporal_source_frames']
            fraction = entry['temporal_fraction']
            original_alpha = mix(original_keys[left], original_keys[right], fraction)
            assert np.array_equal(original_alpha, originals['Y31N096', backing][:, :, 3]), (mode, phase, backing)
            coverage = mix(masks[left], masks[right], fraction)
            if backing in sources:
                assert np.array_equal(coverage, sources[backing])
            sources[backing] = coverage
    assert set(sources) == set(range(22))

    ART.mkdir(exist_ok=False)
    BUILD.mkdir(parents=True, exist_ok=True)
    rows = []
    for (ref, index), f in original_rows.items():
        original = originals[ref, index]
        assert np.array_equal(original[:, :, 3], originals['Y31N096', index][:, :, 3])
        encoding = resources[ref]['rgb_encoding']
        pixels = recolor_coverage(original, sources[index], encoding)
        filename = f['asset']
        (ART / filename).write_bytes(pixels.tobytes())
        rows.append({'frame': f['frame'], 'ref': ref, 'asset': filename, 'bytes': pixels.nbytes,
                     'before_sha256': f['sha256'], 'sha256': digest(pixels.tobytes())})
        if ref == 'Y31N096' and index in keys:
            Image.fromarray(pixels).save(ART / f'WEBENTD-key{keys.index(index):02d}.png')
    (BATCH / 'production.json').write_text(json.dumps({
        'base_manifest_sha256': digest(manifest_raw), 'scale': 2, 'resolution': [90, 112],
        'keyframes': list(reports), 'frames': rows,
    }, indent=2) + '\n', encoding='utf-8')
    print(f'{len(rows)} backings; six protected axes; holes per key: {[r["holes"] for r in reports]}')


if __name__ == '__main__':
    main()
