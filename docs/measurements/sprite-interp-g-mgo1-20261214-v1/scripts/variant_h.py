"""Variante H : silhouette G (corps fondu SDF t=0,5 + ombre de D), recoloration des pixels gagnes.

Couleur d'un pixel du corps intermediaire :
  - couvert par le corps des deux frames natives : couleur Topaz reprojetee (zone fiable) ;
  - couvert par une seule : couleur de cette frame native ;
  - couvert par aucune (cree par le fondu) : couleur native du pixel couvert le plus proche.
Toutes les couleurs restent representables par le runtime (natives Q3m ou reprojetees).
"""
import sys, json, subprocess
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from interp_test import OUT, to_oklab, requant

pal = np.load(OUT / 'palette.npy'); table = np.load(OUT / 'representable_rgb.npy'); tlab = to_oklab(table)
shadow = pal[1, :3]
meta = json.loads((OUT / 'meta.json').read_text())
picks = json.loads((OUT / 'variant_d_picks.json').read_text())
sdf = lambda m: ndimage.distance_transform_edt(~m) - ndimage.distance_transform_edt(m)
stats = {}

for c in range(5):
    d = OUT / f'cycle{c}'; n = len(meta['cycles'][c]['frames'])
    src = [np.array(Image.open(d / 'rgba' / f'f_{k:04d}.png')) for k in range(n)]
    orgb = sorted((d / 'out_rgb').glob('*.png'))
    (d / 'var_H').mkdir(exist_ok=True); share = []
    for p in range(2 * n):
        k = p // 2
        if p % 2 == 0:
            out = src[k]
        else:
            L, R = src[k], src[(k + 1) % n]
            bL, bR = L[..., 3] == 255, R[..., 3] == 255
            rq = requant(np.array(Image.open(orgb[p]).convert('RGB')), tlab, table)
            body = (0.5 * sdf(bL) + 0.5 * sdf(bR)) < 0
            side = R if picks[str(c)][k]['side'] == 'R' else L
            shad = (side[..., 3] == 127) & ~body
            native = np.where(bR[..., None], R[..., :3], L[..., :3])  # couleur native disponible
            cov = bL | bR
            idx = ndimage.distance_transform_edt(~cov, return_distances=False, return_indices=True)
            nearest = native[idx[0], idx[1]]
            rgb = np.where((bL & bR)[..., None], rq,
                  np.where((bL ^ bR)[..., None], np.where(bL[..., None], L[..., :3], R[..., :3]), nearest))
            rgb = np.where(shad[..., None], shadow, rgb)
            a = np.where(body, 255, np.where(shad, 127, 0)).astype(np.uint8)
            out = np.dstack([rgb, a]).astype(np.uint8)
            nb = max(int(body.sum()), 1)
            share.append(((body & bL & bR).sum() / nb, (body & (bL ^ bR)).sum() / nb, (body & ~cov).sum() / nb))
        Image.fromarray(out, 'RGBA').save(d / 'var_H' / f'p_{p:04d}.png')
    s = np.array(share).mean(0); stats[c] = s.round(4).tolist()
    print(c, 'corps: Topaz %.1f%% | une native %.1f%% | aucune %.2f%%' % tuple(100 * s), flush=True)
(OUT / 'variant_h_stats.json').write_text(json.dumps(stats, indent=1))

for c in (0, 2, 4):
    Lf = lambda v, p: np.array(Image.open(OUT / f'cycle{c}/var_{v}/p_{p:04d}.png'))
    n = len(list((OUT / f'cycle{c}/var_Q').glob('*.png'))) // 2
    q = [Lf('Q', 2 * k) for k in range(n)]
    diff = [(np.abs(q[k].astype(int) - q[(k + 1) % n].astype(int)).sum(-1) > 40).sum() for k in range(n)]
    ks = sorted(np.argsort(diff)[-3:])
    al = np.any([x[..., 3] > 0 for x in q], 0); ys, xs = np.where(al)
    y0, y1, x0, x1 = ys.min() - 2, ys.max() + 3, xs.min() - 2, xs.max() + 3
    S = 4; cols = [('Q', 0, 'source k'), ('D', 1, 'D alpha proche'), ('G', 1, 'G hybride'), ('H', 1, 'H recolore'), ('Q', 2, 'source k+1')]
    W, H = (x1 - x0) * S, (y1 - y0) * S
    img = Image.new('RGB', (W * len(cols), (H + 18) * len(ks)), (15, 15, 15)); dr = ImageDraw.Draw(img)
    for r, k in enumerate(ks):
        for j, (v, o, lab) in enumerate(cols):
            p = (2 * k + o) % (2 * n); im = Image.fromarray(Lf(v, p)[y0:y1, x0:x1], 'RGBA').resize((W, H), Image.NEAREST)
            t = Image.new('RGB', (W, H), (40, 44, 38)); t.paste(im, (0, 0), im); img.paste(t, (j * W, r * (H + 18) + 18))
            dr.text((j * W + 4, r * (H + 18) + 3), f'{lab}  (k={k})', fill='white')
    img.save(OUT / f'zoom-H-cycle{c}.png')

for c in range(5):
    d = OUT / f'cycle{c}'; n = len(meta['cycles'][c]['frames'])
    for bgname, bg in (('sombre', (40, 44, 38)), ('clair', (190, 186, 170))):
        tmp = d / f'sheetH_{bgname}'; tmp.mkdir(exist_ok=True)
        labs = ('Q3m x2 15 fps (jeu)', 'D alpha proche 30', 'G hybride 30', 'H recolore 30')
        for p in range(2 * n):
            ims = [np.array(Image.open(d / f'var_{v}' / f'p_{p:04d}.png')) for v in 'QDGH']
            Hh, W = ims[0].shape[:2]; s = 2
            img = Image.new('RGB', (4 * W * s, Hh * s + 22), (16, 16, 16)); dr = ImageDraw.Draw(img)
            for j, (im, lab) in enumerate(zip(ims, labs)):
                t = Image.new('RGB', (W * s, Hh * s), bg); x = Image.fromarray(im, 'RGBA').resize((W * s, Hh * s), Image.NEAREST)
                t.paste(x, (0, 0), x); img.paste(t, (j * W * s, 22)); dr.text((j * W * s + 6, 5), lab, fill='white')
            img.save(tmp / f's_{p:04d}.png')
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-stream_loop', '7', '-framerate', '30',
                        '-i', str(tmp / 's_%04d.png'), '-c:v', 'libx264', '-crf', '10', '-pix_fmt', 'yuv420p',
                        str(OUT / f'compare-H-cycle{c}-{bgname}.mp4')], check=True)
print('done')
