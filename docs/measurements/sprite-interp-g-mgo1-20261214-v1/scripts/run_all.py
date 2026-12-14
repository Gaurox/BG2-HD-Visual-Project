"""Recette G sur tout le gobelin MGO1 (20 BAM) + mesure du poids catalogue V7 x2.

Lecture seule sur le projet. Ecrit dans ce dossier :
  work/<RESREF>/cycle<c>/...  entrees/sorties Topaz
  leaves/native/<RESREF>.registry   feuille reecrite sans interpolation (controle du writer)
  leaves/interp/<RESREF>.registry   feuille natifs + intermediaires G, cycles en timeline 30 fps
  report.json
Hypothese de boucle : WK, SC, SD, TW bouclent ; A1, A2, DE, GH, GU, SL sont des cycles simples.
"""
import json, os, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = Path(r'G:/AI/BG2_Upscale')
GEN = ROOT / 'docs/measurements/q3m-icewind-full-x2-20261006-v1'
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
sys.path.insert(0, str(HERE.parent / 'sprite-interp-test-mgo1wk-20261214'))
from interp_test import to_oklab  # noqa: E402
import palette_partner_registry as leaves  # noqa: E402
import run_creature_sprite_x2 as registry  # noqa: E402
from q3m_family_witnesses import source_plan  # noqa: E402

ANIM, PREFIX = '0xE400', 'MGO1'
LOOPING = ('WK', 'SC', 'SD', 'TW')
TVAI = Path('C:/Program Files/Topaz Labs LLC/Topaz Video AI/ffmpeg.exe')
TVAI_MODELS = 'C:/ProgramData/Topaz Labs LLC/Topaz Video AI/models'
MIN_CANVAS = 160
REUSE_TOPAZ = os.environ.get('REUSE_TOPAZ') == '1'  # entrees identiques : sorties Topaz du run precedent
load = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))
sdf = lambda m: ndimage.distance_transform_edt(~m) - ndimage.distance_transform_edt(m)


def candidates(profile, pal):
    """Toutes les paires (I, code) canoniques de classe materiau et leur couleur runtime."""
    mat = np.where(profile.classes >= 3)[0]
    I, C = [], []
    for i in mat:
        I.append(i); C.append(0)
        for b in range(4):
            if profile.table[i, b] == i: continue
            for f in range(1, 8): I.append(i); C.append((b << 3) | f)
    I = np.array(I, np.uint8); C = np.array(C, np.uint8)
    j = profile.table[I, C >> 3]; f = (C & 7).astype(np.uint16)[:, None]
    rgb = ((pal[I, :3].astype(np.uint16) * (8 - f) + pal[j, :3].astype(np.uint16) * f + 4) >> 3).astype(np.uint8)
    return I, C, cKDTree(to_oklab(rgb))


def representatives(i, w, h):
    native = i[::2, ::2]; reps = np.full(256, 0xffff, np.uint16)
    vals, first = np.unique(native.reshape(-1), return_index=True)
    reps[vals] = first.astype(np.uint16) if w * h <= 0xfffe else np.minimum(first, 0xfffe)
    return reps


def run_topaz(src_dir, out_dir):
    env = dict(os.environ, TVAI_MODEL_DIR=TVAI_MODELS, TVAI_MODEL_DATA_DIR=TVAI_MODELS)
    out_dir.mkdir(exist_ok=True)
    subprocess.run([str(TVAI), '-hide_banner', '-loglevel', 'error', '-y', '-framerate', '15',
                    '-i', str(src_dir / 'in_%04d.png'), '-vf', 'tvai_fi=model=apo-8:fps=30:rdt=-0.01:device=-2',
                    '-pix_fmt', 'rgb24', str(out_dir / 'out_%04d.png')], check=True, env=env,
                   stderr=subprocess.DEVNULL)
    return sorted(out_dir.glob('out_*.png'))


def process_resource(res, leaf, profile, pal, cand, timing):
    ref = res['resref']; loop = ref[4:6] in LOOPING
    Icand, Ccand, tree = cand
    frames = [dict(f, guide=f['I'].copy(), dep=np.frombuffer(bytes(f['dep']), np.uint8).copy()) for f in leaf['frames']]
    native_frames = list(frames)
    new_cycles = []; stats = dict(cycles=0, intermediates=0, topaz_s=0.0, build_s=0.0, sides='')
    for c, cycle in enumerate(leaf['cycles']):
        if not cycle:
            new_cycles.append([]); continue
        n = len(cycle); stats['cycles'] += 1
        geo = [frames[fi]['geometry'] for fi in cycle]
        rgba = [profile.decode(frames[fi]['I'], frames[fi]['F'], pal) for fi in cycle]
        x0 = min(-2 * g[2] for g in geo); y0 = min(-2 * g[3] for g in geo)
        x1 = max(2 * (g[0] - g[2]) for g in geo); y1 = max(2 * (g[1] - g[3]) for g in geo)
        W, H = x1 - x0, y1 - y0
        CW, CH = max(MIN_CANVAS, W + 48), max(MIN_CANVAS, H + 48); CW += CW % 2; CH += CH % 2
        ox, oy = (CW - W) // 2 - x0, (CH - H) // 2 - y0
        ox -= ox % 2; oy -= oy % 2  # ancre paire : centre natif entier
        d = HERE / 'work' / ref / f'cycle{c}'; (d / 'in').mkdir(parents=True, exist_ok=True)
        cans = []
        for (w, h, cx, cy, _), im in zip(geo, rgba):
            can = np.zeros((CH, CW, 4), np.uint8); px, py = ox - 2 * cx, oy - 2 * cy
            can[py:py + 2 * h, px:px + 2 * w] = im; cans.append(can)
        seq = cans + ([cans[0]] if loop else [])
        for k, can in enumerate(seq):
            op = can[..., 3] > 0
            if op.any():
                idx = ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
                rgb = can[..., :3][idx[0], idx[1]]
            else:
                rgb = np.zeros((CH, CW, 3), np.uint8)
            Image.fromarray(rgb, 'RGB').save(d / 'in' / f'in_{k:04d}.png')
        t0 = time.perf_counter()
        expected = 2 * (len(seq) - 1) + 1
        out = sorted((d / 'out').glob('out_*.png'))
        if REUSE_TOPAZ and len(out) in (expected, expected - 1):
            stats['topaz_reused'] = True
        else:
            out = run_topaz(d / 'in', d / 'out')
        stats['topaz_s'] += time.perf_counter() - t0
        t0 = time.perf_counter()
        transitions = n if loop else n - 1
        assert len(out) >= 2 * transitions, (ref, c, len(out))
        timeline = []
        for k in range(n):
            timeline.append(cycle[k])
            if k >= transitions: continue
            L, R = cans[k], cans[(k + 1) % n]
            rgb = np.asarray(Image.open(out[2 * k + 1]).convert('RGB'))
            m = (L[..., 3] > 0) | (R[..., 3] > 0)
            if m.any():
                lab = to_oklab(rgb[m])
                eL = np.sqrt(((lab - to_oklab(L[..., :3][m])) ** 2).sum(-1)).mean()
                eR = np.sqrt(((lab - to_oklab(R[..., :3][m])) ** 2).sum(-1)).mean()
            else:
                eL = eR = 0.0
            side = R if eR < eL else L; stats['sides'] += 'R' if eR < eL else 'L'
            bL, bR = L[..., 3] == 255, R[..., 3] == 255
            body = ((0.5 * sdf(bL) + 0.5 * sdf(bR)) < 0) if (bL.any() or bR.any()) else bL
            shad = (side[..., 3] == 127) & ~body
            Ip = np.zeros((CH, CW), np.uint8); Cp = np.zeros((CH, CW), np.uint8)
            Ip[shad] = 1
            if body.any():
                _, nn = tree.query(to_oklab(rgb[body]))
                Ip[body] = Icand[nn]; Cp[body] = Ccand[nn]
            vis = Ip > 0
            if not vis.any():  # frame vide : reutiliser la frame native gauche
                continue
            ys, xs = np.where(vis)
            bx0 = xs.min() - ((xs.min() - ox) % 2); by0 = ys.min() - ((ys.min() - oy) % 2)
            bx1 = xs.max() + 1; by1 = ys.max() + 1; bx1 += (bx1 - bx0) % 2; by1 += (by1 - by0) % 2
            i = np.ascontiguousarray(Ip[by0:by1, bx0:bx1]); code = np.ascontiguousarray(Cp[by0:by1, bx0:bx1])
            w, h = i.shape[1] // 2, i.shape[0] // 2; cx, cy = (ox - bx0) // 2, (oy - by0) // 2
            frames.append(dict(geometry=(w, h, cx, cy, 0), I=i, F=code, guide=i.copy(),
                               dep=profile.dependencies(i, code), representatives=representatives(i, w, h)))
            timeline.append(len(frames) - 1); stats['intermediates'] += 1
        new_cycles.append(timeline)
        stats['build_s'] += time.perf_counter() - t0
    return native_frames, frames, new_cycles, loop, stats


def main():
    prod = load(GEN / 'production.json'); output = ROOT / prod['pack_directory']
    cat = registry.read_sealed_catalog_index(output / 'CreatureSprites-XN.catalog', prod['pack']['catalog_sha256'])
    resources, _, _ = source_plan(GEN / 'selection.json', 'monster_icewind')
    by_ref = {r['resref']: r for r in resources}
    for s in ('native', 'interp'): (HERE / 'leaves' / s).mkdir(parents=True, exist_ok=True)
    report = dict(resources=[], assumptions=dict(looping=LOOPING, topaz='apo-8 fps=30 rdt=-0.01', variant='G'))
    cand_cache = {}
    t_all = time.perf_counter()
    for route in [r for r in cat['directory'] if r['animation_id'] == ANIM]:
        ref = route['resref']; res = by_ref[ref]; profile = res['profile']
        orig = output / Path(cat['shards'][route['shard_index']]['registry']).name
        leaf = leaves.inspect(orig, include_frames=True)['resources'][0]
        pal = np.column_stack((profile.fitting[0], np.full(256, 255, np.uint8))); pal[0] = 0; pal[1, 3] = 127
        key = (profile.fitting[0].tobytes(), profile.table.tobytes())  # palette propre a chaque BAM
        if key not in cand_cache: cand_cache[key] = candidates(profile, pal)
        nat, allf, cycles, loop, st = process_resource(res, leaf, profile, pal, cand_cache[key], None)
        out = {}
        for kind, fr, cy in (('native', nat, leaf['cycles']), ('interp', allf, cycles)):
            dst = HERE / 'leaves' / kind / f'{ref}.registry'
            if dst.exists(): dst.unlink()
            info = leaves.write(dst, [dict(resref=ref, source_sha256=leaf['source_sha256'], frames=fr,
                                           cycles=[list(map(int, c)) for c in cy])], profile)
            out[kind] = dict(bytes=dst.stat().st_size, index_bytes=info['index_bytes'], frames=info['frame_count'])
        row = dict(resref=ref, loop=loop, original_bytes=orig.stat().st_size, **{k: v for k, v in out.items()}, **st)
        report['resources'].append(row)
        print(json.dumps({k: row[k] for k in ('resref', 'loop', 'original_bytes')} |
                         {'native': out['native']['bytes'], 'interp': out['interp']['bytes'],
                          'frames': f"{out['native']['frames']}->{out['interp']['frames']}",
                          'topaz_s': round(st['topaz_s'], 1), 'build_s': round(st['build_s'], 1)}), flush=True)
    rs = report['resources']
    tot = lambda k, f: sum(r[k][f] for r in rs)
    report['totals'] = dict(original_bytes=sum(r['original_bytes'] for r in rs),
                            native_bytes=tot('native', 'bytes'), interp_bytes=tot('interp', 'bytes'),
                            native_index_bytes=tot('native', 'index_bytes'), interp_index_bytes=tot('interp', 'index_bytes'),
                            native_frames=tot('native', 'frames'), interp_frames=tot('interp', 'frames'),
                            topaz_s=round(sum(r['topaz_s'] for r in rs), 1), build_s=round(sum(r['build_s'] for r in rs), 1),
                            wall_s=round(time.perf_counter() - t_all, 1))
    (HERE / 'report.json').write_text(json.dumps(report, indent=1, default=str))
    print('TOTALS', json.dumps(report['totals']))


if __name__ == '__main__':
    main()
