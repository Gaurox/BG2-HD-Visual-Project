"""Recette G sur MGO1 avec un seul appel Topaz pour tous les cycles.

Tous les cycles (fermeture comprise pour les boucles) sont mis bout a bout dans une seule
sequence, sur un canevas commun (le plus grand), chaque cycle centre avec un decalage pair.
Les phases calculees a la jonction de deux cycles sont ignorees.
Sorties : batched/work, batched/leaves/interp, batched/report.json + comparaison au run cycle par cycle.
"""
import json, os, subprocess, sys, time
from pathlib import Path
import numpy as np
from PIL import Image
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run_all as ra  # noqa: E402
from run_all import candidates, representatives, sdf, to_oklab, leaves, registry, source_plan, load  # noqa: E402

OUT = HERE / 'batched'


def main():
    t_all = time.perf_counter()
    prod = load(ra.GEN / 'production.json'); output = ra.ROOT / prod['pack_directory']
    cat = registry.read_sealed_catalog_index(output / 'CreatureSprites-XN.catalog', prod['pack']['catalog_sha256'])
    by_ref = {r['resref']: r for r in source_plan(ra.GEN / 'selection.json', 'monster_icewind')[0]}
    jobs = []  # un job par cycle non vide
    t0 = time.perf_counter()
    for route in [r for r in cat['directory'] if r['animation_id'] == ra.ANIM]:
        ref = route['resref']; res = by_ref[ref]; profile = res['profile']
        orig = output / Path(cat['shards'][route['shard_index']]['registry']).name
        leaf = leaves.inspect(orig, include_frames=True)['resources'][0]
        pal = np.column_stack((profile.fitting[0], np.full(256, 255, np.uint8))); pal[0] = 0; pal[1, 3] = 127
        frames = [dict(f, guide=f['I'].copy(), dep=np.frombuffer(bytes(f['dep']), np.uint8).copy()) for f in leaf['frames']]
        loop = ref[4:6] in ra.LOOPING
        for c, cycle in enumerate(leaf['cycles']):
            if not cycle: continue
            geo = [frames[fi]['geometry'] for fi in cycle]
            rgba = [profile.decode(frames[fi]['I'], frames[fi]['F'], pal) for fi in cycle]
            x0 = min(-2 * g[2] for g in geo); y0 = min(-2 * g[3] for g in geo)
            x1 = max(2 * (g[0] - g[2]) for g in geo); y1 = max(2 * (g[1] - g[3]) for g in geo)
            jobs.append(dict(ref=ref, c=c, cycle=list(cycle), loop=loop, geo=geo, rgba=rgba, box=(x0, y0, x1, y1),
                             profile=profile, pal=pal, frames=frames, leaf=leaf))
    W = max(j['box'][2] - j['box'][0] for j in jobs); H = max(j['box'][3] - j['box'][1] for j in jobs)
    CW, CH = max(ra.MIN_CANVAS, W + 48), max(ra.MIN_CANVAS, H + 48); CW += CW % 2; CH += CH % 2
    inp = OUT / 'work' / 'in'; inp.mkdir(parents=True, exist_ok=True)
    g = 0
    for j in jobs:
        x0, y0, x1, y1 = j['box']
        ox, oy = (CW - (x1 - x0)) // 2 - x0, (CH - (y1 - y0)) // 2 - y0; ox -= ox % 2; oy -= oy % 2
        j['anchor'] = (ox, oy); cans = []
        for (w, h, cx, cy, _), im in zip(j['geo'], j['rgba']):
            can = np.zeros((CH, CW, 4), np.uint8); px, py = ox - 2 * cx, oy - 2 * cy
            can[py:py + 2 * h, px:px + 2 * w] = im; cans.append(can)
        j['cans'] = cans; j['start'] = g
        for can in cans + ([cans[0]] if j['loop'] else []):
            op = can[..., 3] > 0
            idx = ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
            Image.fromarray(can[..., :3][idx[0], idx[1]], 'RGB').save(inp / f'in_{g:05d}.png'); g += 1
    prep_s = time.perf_counter() - t0
    t0 = time.perf_counter()
    env = dict(os.environ, TVAI_MODEL_DIR=ra.TVAI_MODELS, TVAI_MODEL_DATA_DIR=ra.TVAI_MODELS)
    od = OUT / 'work' / 'out'; od.mkdir(exist_ok=True)
    subprocess.run([str(ra.TVAI), '-hide_banner', '-loglevel', 'error', '-y', '-framerate', '15',
                    '-i', str(inp / 'in_%05d.png'), '-vf', 'tvai_fi=model=apo-8:fps=30:rdt=-0.01:device=-2',
                    '-pix_fmt', 'rgb24', str(od / 'out_%05d.png')], check=True, env=env, stderr=subprocess.DEVNULL)
    topaz_s = time.perf_counter() - t0
    out = sorted(od.glob('out_*.png')); assert len(out) >= 2 * g - 2, (len(out), g)
    print(json.dumps(dict(cycles=len(jobs), input_frames=g, output_frames=len(out), canvas=[CW, CH],
                          prep_s=round(prep_s, 1), topaz_s=round(topaz_s, 1))), flush=True)

    t0 = time.perf_counter(); cand_cache = {}; per_ref = {}; diffs = []
    (OUT / 'leaves' / 'interp').mkdir(parents=True, exist_ok=True)
    for j in jobs:
        ref = j['ref']; profile, pal = j['profile'], j['pal']
        key = (profile.fitting[0].tobytes(), profile.table.tobytes())
        if key not in cand_cache: cand_cache[key] = candidates(profile, pal)
        Icand, Ccand, tree = cand_cache[key]
        st = per_ref.setdefault(ref, dict(frames=j['frames'], leaf=j['leaf'], profile=profile, cycles={}))
        frames = st['frames']; cans = j['cans']; n = len(cans); ox, oy = j['anchor']
        transitions = n if j['loop'] else n - 1; timeline = []
        # reference : sortie Topaz du run cycle par cycle (canevas propre au cycle)
        ref_dir = HERE / 'work' / ref / f"cycle{j['c']}" / 'out'
        ref_out = sorted(ref_dir.glob('out_*.png'))
        x0, y0, x1, y1 = j['box']
        rCW, rCH = max(ra.MIN_CANVAS, x1 - x0 + 48), max(ra.MIN_CANVAS, y1 - y0 + 48); rCW += rCW % 2; rCH += rCH % 2
        rox, roy = (rCW - (x1 - x0)) // 2 - x0, (rCH - (y1 - y0)) // 2 - y0; rox -= rox % 2; roy -= roy % 2
        for k in range(n):
            timeline.append(j['cycle'][k])
            if k >= transitions: continue
            L, R = cans[k], cans[(k + 1) % n]
            rgb = np.asarray(Image.open(out[2 * (j['start'] + k) + 1]).convert('RGB'))
            m = (L[..., 3] > 0) | (R[..., 3] > 0)
            if ref_out:
                rr = np.asarray(Image.open(ref_out[2 * k + 1]).convert('RGB'))
                # aligner : meme ancre absolue (ox,oy) <-> (rox,roy)
                dx, dy = ox - rox, oy - roy
                ys, xs = np.where(m)
                ok = (ys - dy >= 0) & (ys - dy < rCH) & (xs - dx >= 0) & (xs - dx < rCW)
                diffs.append((k, transitions, j['ref'], j['c'], float(np.abs(rgb[ys[ok], xs[ok]].astype(int) - rr[ys[ok] - dy, xs[ok] - dx].astype(int)).mean())))
            lab = to_oklab(rgb[m])
            eL = np.sqrt(((lab - to_oklab(L[..., :3][m])) ** 2).sum(-1)).mean()
            eR = np.sqrt(((lab - to_oklab(R[..., :3][m])) ** 2).sum(-1)).mean()
            side = R if eR < eL else L
            bL, bR = L[..., 3] == 255, R[..., 3] == 255
            body = (0.5 * sdf(bL) + 0.5 * sdf(bR)) < 0
            shad = (side[..., 3] == 127) & ~body
            Ip = np.zeros(body.shape, np.uint8); Cp = np.zeros(body.shape, np.uint8); Ip[shad] = 1
            if body.any():
                _, nn = tree.query(to_oklab(rgb[body])); Ip[body] = Icand[nn]; Cp[body] = Ccand[nn]
            vis = Ip > 0
            if not vis.any(): continue
            ys, xs = np.where(vis)
            bx0 = xs.min() - ((xs.min() - ox) % 2); by0 = ys.min() - ((ys.min() - oy) % 2)
            bx1 = xs.max() + 1; by1 = ys.max() + 1; bx1 += (bx1 - bx0) % 2; by1 += (by1 - by0) % 2
            i = np.ascontiguousarray(Ip[by0:by1, bx0:bx1]); code = np.ascontiguousarray(Cp[by0:by1, bx0:bx1])
            w, h = i.shape[1] // 2, i.shape[0] // 2; cx, cy = (ox - bx0) // 2, (oy - by0) // 2
            frames.append(dict(geometry=(w, h, cx, cy, 0), I=i, F=code, guide=i.copy(),
                               dep=profile.dependencies(i, code), representatives=representatives(i, w, h)))
            timeline.append(len(frames) - 1)
        st['cycles'][j['c']] = timeline
    rows = []
    for ref, st in per_ref.items():
        cycles = [st['cycles'].get(c, []) for c in range(len(st['leaf']['cycles']))]
        dst = OUT / 'leaves' / 'interp' / f'{ref}.registry'
        if dst.exists(): dst.unlink()
        info = leaves.write(dst, [dict(resref=ref, source_sha256=st['leaf']['source_sha256'], frames=st['frames'],
                                       cycles=[list(map(int, c)) for c in cycles])], st['profile'])
        unb = HERE / 'leaves' / 'interp' / f'{ref}.registry'
        rows.append(dict(resref=ref, bytes=dst.stat().st_size, index_bytes=info['index_bytes'], frames=info['frame_count'],
                         unbatched_bytes=unb.stat().st_size))
    build_s = time.perf_counter() - t0
    pos = {}
    for k, t, r, c, v in diffs:
        tag = 'premiere' if k == 0 else ('derniere' if k == t - 1 else 'milieu')
        pos.setdefault(tag, []).append(v)
    print(json.dumps({t: [round(float(np.mean(v)), 3), round(float(np.max(v)), 3), len(v)] for t, v in pos.items()}))
    (OUT / 'diffs.json').write_text(json.dumps(diffs))
    d = np.array([x[-1] for x in diffs])
    rep = dict(timings=dict(prep_s=round(prep_s, 1), topaz_s=round(topaz_s, 1), build_s=round(build_s, 1),
                            wall_s=round(time.perf_counter() - t_all, 1)),
               canvas=[CW, CH], input_frames=g, resources=rows,
               totals=dict(bytes=sum(r['bytes'] for r in rows), unbatched_bytes=sum(r['unbatched_bytes'] for r in rows),
                           index_bytes=sum(r['index_bytes'] for r in rows), frames=sum(r['frames'] for r in rows)),
               topaz_batched_vs_per_cycle_rgb_mae=dict(mean=round(float(d.mean()), 3), p95=round(float(np.percentile(d, 95)), 3),
                                                       max=round(float(d.max()), 3), n=int(d.size)))
    (OUT / 'report.json').write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ('timings', 'totals', 'topaz_batched_vs_per_cycle_rgb_mae')}))


if __name__ == '__main__':
    main()
