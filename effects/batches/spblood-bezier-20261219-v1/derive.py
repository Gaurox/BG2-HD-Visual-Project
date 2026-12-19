"""Derive smoothed SPBLOOD backings and splice them into a Steam dev candidate."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
sys.path.insert(0, str(ROOT / 'effects/batches/webentd-sdf-branches-20261206-v1'))
sys.path.append(str(ROOT / '.tools/potracer'))

from build_spatial_spline_alpha import potrace_alpha
import effect_storage
import stage

RESOURCE = ROOT / 'effects/ressources/SPBLOOD'
NATIVE = RESOURCE / 'runs/spblood-seedvr7b-x4-20261017-v1/00-frames-x1'
TEMPORAL = RESOURCE / 'runs/spblood-apollo30-native-retimed-20261017-v1/02-interpolation'
PACK = RESOURCE / 'packs/spblood-7b-x4-apollo30-native-20261017-v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest().upper()


def load(path):
    return json.loads(path.read_bytes())


def checked(path, expected):
    data = path.read_bytes()
    assert sha(data) == expected.upper(), path
    return data


def mix(left, right, fraction):
    return np.rint(left.astype(np.float32)*(1-fraction) + right.astype(np.float32)*fraction).astype(np.uint8)


def reconstruct(base):
    # Pad the native canvas before tracing to allow smooth edges at its border.
    pad = np.pad(base, 2)
    nearest = pad.repeat(4, 0).repeat(4, 1).astype(np.uint8)*255
    traced, _ = potrace_alpha(nearest, threshold=0, alphamax=.65,
                              opttolerance=.1, supersample=8, band=6)
    h, w = pad.shape
    support = traced.reshape(h,4,w,4).max((1,3))
    missing = pad & (support == 0)
    if missing.any():
        # The continuous-field method accepted for tiny insect silhouettes
        # restores the rare lost native cell without reverting the whole pose.
        ss = 8
        high = pad.repeat(4*ss,0).repeat(4*ss,1).astype(np.float32)
        field = ndi.gaussian_filter(high, .4*4*ss, mode='constant', truncate=4)
        continuous = np.rint((field>=.5).reshape(h*4,ss,w*4,ss).mean((1,3))*255).astype(np.uint8)
        repair = ndi.binary_dilation(missing.repeat(4,0).repeat(4,1), iterations=1)
        traced[repair] = np.maximum(traced[repair], continuous[repair])
    # Preserve solid interior and every occupied source cell.
    core = ndi.binary_erosion(pad, structure=np.ones((3,3),bool)).repeat(4,0).repeat(4,1)
    assert np.all(traced[core]==255)
    assert np.all(traced.reshape(h,4,w,4).max((1,3))[pad]>0)
    full = traced[8:-8,8:-8]
    old = base.repeat(4,0).repeat(4,1).astype(np.uint8)*255
    return old, full, int(missing.sum())


def derive(output):
    native, temporal, pack = [load(p/'manifest.json') for p in (NATIVE,TEMPORAL,PACK)]
    masks = {}
    key_checks = []
    for row in native['frames']:
        source = NATIVE/'rgba'/row['file']
        checked(source,row['rgba_sha256'])
        alpha = np.asarray(Image.open(source).convert('RGBA'))[:,:,3]
        assert set(np.unique(alpha)) <= {0,255}
        old, smooth, repaired = reconstruct(alpha>0)
        masks[row['frame']] = (old,smooth)
        key_checks.append(dict(frame=row['frame'], repaired_native_cells=repaired,
                               mass_ratio=float(smooth.sum()/old.sum())))

    frames = {row['frame']:row for row in temporal['frames']}
    replacements = {}
    checks = []
    for entry in pack['frames']:
        # The pack contains 110 distinct backings for 120 loop/once phases.
        tid = int(Path(entry['source']).stem.split('_')[-1])
        frame = frames[tid]
        assert entry['sha256'].upper()==frame['raw_rgba_x4_sha256'].upper()
        raw = checked(PACK/entry['asset'],entry['sha256'])
        w,h = entry['physical_size_x4']
        rgba = np.frombuffer(raw,np.uint8).reshape(h,w,4)
        left,right = frame['temporal_source_frames']
        fraction = frame['temporal_fraction']
        original = mix(masks[left][0],masks[right][0],fraction)
        smooth = mix(masks[left][1],masks[right][1],fraction)
        x,y,x2,y2 = frame['runtime_crop_box_x4']
        old_alpha = rgba[:,:,3]
        assert np.array_equal(old_alpha,original[y:y2,x:x2]), entry['asset']
        a = smooth[y:y2,x:x2]
        # Preserve the existing carrier rectangle. No new coverage at a crop
        # edge may extend beyond the native logical rectangle.
        outside = int(smooth.sum()-a.sum())
        visible = old_alpha>0
        straight = np.frombuffer(checked(TEMPORAL/frame['straight_raw_rgba_x4'],
                                 frame['straight_raw_rgba_x4_sha256']),np.uint8).reshape(h,w,4)
        assert np.array_equal(straight[:,:,3],old_alpha)
        rgb = straight[:,:,:3].copy()
        added = (a>0)&~visible
        if added.any():
            nearest=ndi.distance_transform_edt(~visible,return_distances=False,return_indices=True)
            rgb[added]=rgb[tuple(nearest)][added]
        updated=np.dstack((np.rint(rgb.astype(np.float32)*a[:,:,None]/255).astype(np.uint8),a))
        unchanged=a==old_alpha
        updated[unchanged]=rgba[unchanged]
        assert np.all(updated[:,:,:3]<=updated[:,:,3,None])
        assert np.array_equal(updated[unchanged],rgba[unchanged])
        assert not np.any(updated[a==0]) and a.any()
        normal=np.dstack((rgb,a))
        normal[a==0]=0
        normal[unchanged]=straight[unchanged]
        assert np.array_equal(normal[unchanged],straight[unchanged])
        # X33N31 is the normal-blend companion of the same production. Thirty
        # old native backings were physically shared with SPBLOOD. Their new
        # edge alpha requires independent straight and premultiplied backings.
        for ref,result,source_sha in (
            ('SPBLOOD',updated.tobytes(),entry['sha256']),
            ('X33N31',normal.tobytes(),frame['straight_raw_rgba_x4_sha256'])):
            (output/f'EFX4-{ref}-frame{entry["frame"]:03d}.rgba').write_bytes(result)
            replacements[(ref,entry['frame'])]=result
            checks.append(dict(resref=ref,frame=entry['frame'],source_sha256=source_sha,sha256=sha(result),
                               old_mass=int(old_alpha.sum()),new_mass=int(a.sum()),
                               clipped_alpha_mass=outside,added_texels=int(added.sum())))
    assert len(replacements)==220
    return replacements,key_checks,checks


def prepare(game, run):
    source=game/'iee-assets/effects'
    manifest=load(source/'manifest.json')
    original=copy.deepcopy(manifest)
    before={name:stage.fingerprint(source/name) for name in stage.FILES}
    textures=run/'frames'
    textures.mkdir(parents=True,exist_ok=False)
    replacements,keys,checks=derive(textures)
    assert max(x['clipped_alpha_mass'] for x in checks) <= 255*16, checks
    downscale=stage.load_module('effect_x2','effects/research/rgba-x2-20261122-v1/build.py')
    effect_storage.validate_layout=downscale.validate_layout_v4
    ids=effect_storage.read_map(source,manifest)
    selected=[i for i,f in enumerate(manifest['frames']) if f['resref'] in ('SPBLOOD','X33N31')]
    assert len(selected)==220
    selected_set=set(selected)
    assert not any(j in selected_set and i not in selected_set for i,j in enumerate(ids))
    new_ids=ids.copy()
    patch={}
    by_key={(x['resref'],x['frame']):x for x in checks}
    for i in selected:
        f=manifest['frames'][i]
        idx=f['resource_frame']
        key=(f['resref'],idx)
        check=by_key[key]
        assert idx==check['frame'] and f['sha256']==check['source_sha256']
        data=replacements[key]
        assert len(data)==f['bytes']
        new_ids[i]=i
        patch[i]=data
        f.update(sha256=sha(data),source=(textures/f['asset']).relative_to(ROOT).as_posix(),
                 source_pack=run.relative_to(ROOT).as_posix())
    for resource in manifest['resources']:
        if resource['resref'] in ('SPBLOOD','X33N31'):
            resource['visual_treatment']='Native Potrace Bézier alphamax 0.65, guarded tiny cells, before temporal mixing; x4 '+resource['rgb_encoding']
    assert all(f==original['frames'][i] for i,f in enumerate(manifest['frames']) if i not in selected_set)
    candidate=run/'candidate'
    candidate.mkdir()
    untouched=stage.splice(source,candidate,manifest,ids,new_ids,patch)
    for name in (stage.REGISTRY,stage.DICTIONARY):
        shutil.copyfile(source/name,candidate/name)
    (candidate/'manifest.json').write_text(json.dumps(manifest),encoding='utf-8')
    assert effect_storage.read_map(candidate,manifest)==new_ids
    after={name:stage.fingerprint(candidate/name) for name in stage.FILES}
    assert before[stage.REGISTRY]==after[stage.REGISTRY] and before[stage.DICTIONARY]==after[stage.DICTIONARY]
    assert before=={name:stage.fingerprint(source/name) for name in stage.FILES}
    report=dict(before=before,candidate=after,untouched_stream_sha256=untouched,
                native_keys=keys,frames=checks,logical_frames=220)
    (run/'staging.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print('110 SPBLOOD and 110 normal companion backings; other compressed bytes unchanged',untouched,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game',type=Path,required=True)
    parser.add_argument('--run',type=Path,required=True)
    args=parser.parse_args()
    prepare(args.game.resolve(strict=True),args.run.resolve())
