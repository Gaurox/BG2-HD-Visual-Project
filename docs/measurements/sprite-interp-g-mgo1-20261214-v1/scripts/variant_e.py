"""Variantes E/F : fondu entre les deux silhouettes natives.

Chaque classe d'alpha (corps 255, ombre 127) est convertie en champ de distance signe ;
la silhouette intermediaire = seuil a 0 de (1-t)*SDF_gauche + t*SDF_droite.
Hors zones en mouvement, les deux silhouettes coincident et le resultat est identique.
  E : t = 0,5 (milieu temporel)
  F : t = position estimee du contenu Topaz, eL/(eL+eR) (variant_d_picks.json)
RGB = sortie Topaz reprojetee sur les couleurs runtime (comme B/D). Alpha reste {0,127,255}.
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


def sdf(mask):
    return ndimage.distance_transform_edt(~mask) - ndimage.distance_transform_edt(mask)  # <0 dedans


def blend_mask(mL, mR, t):
    if not mL.any() and not mR.any():
        return mL
    return ((1 - t) * sdf(mL) + t * sdf(mR)) < 0


stats = {}
for c in range(5):
    d = OUT / f'cycle{c}'; n = len(meta['cycles'][c]['frames'])
    src = [np.array(Image.open(d / 'rgba' / f'f_{k:04d}.png')) for k in range(n)]
    orgb = sorted((d / 'out_rgb').glob('*.png'))
    for v in 'EF': (d / f'var_{v}').mkdir(exist_ok=True)
    ts = []
    for p in range(2 * n):
        k = p // 2
        if p % 2 == 0:
            for v in 'EF': Image.fromarray(src[k], 'RGBA').save(d / f'var_{v}' / f'p_{p:04d}.png')
            continue
        L, R = src[k], src[(k + 1) % n]
        rq = requant(np.array(Image.open(orgb[p]).convert('RGB')), tlab, table)
        pk = picks[str(c)][k]; tF = pk['err_left'] / (pk['err_left'] + pk['err_right']); ts.append(tF)
        for v, t in (('E', 0.5), ('F', tF)):
            body = blend_mask(L[..., 3] == 255, R[..., 3] == 255, t)
            shad = blend_mask(L[..., 3] == 127, R[..., 3] == 127, t) & ~body
            a = np.where(body, 255, np.where(shad, 127, 0)).astype(np.uint8)
            out = np.dstack([np.where(shad[..., None], shadow, rq), a]).astype(np.uint8)
            Image.fromarray(out, 'RGBA').save(d / f'var_{v}' / f'p_{p:04d}.png')
    stats[c] = float(np.median(ts)); print(c, 't_F median %.3f' % stats[c], flush=True)

for c in (0, 2, 4):
    Lf = lambda v, p: np.array(Image.open(OUT / f'cycle{c}/var_{v}/p_{p:04d}.png'))
    n = len(list((OUT / f'cycle{c}/var_Q').glob('*.png'))) // 2
    q = [Lf('Q', 2 * k) for k in range(n)]
    diff = [(np.abs(q[k].astype(int) - q[(k + 1) % n].astype(int)).sum(-1) > 40).sum() for k in range(n)]
    ks = sorted(np.argsort(diff)[-3:])
    al = np.any([x[..., 3] > 0 for x in q], 0); ys, xs = np.where(al)
    y0, y1, x0, x1 = ys.min() - 2, ys.max() + 3, xs.min() - 2, xs.max() + 3
    S = 4; cols = [('Q', 0, 'source k'), ('D', 1, 'D alpha proche'), ('E', 1, 'E fondu t=0,5'), ('F', 1, 'F fondu t Topaz'), ('Q', 2, 'source k+1')]
    W, H = (x1 - x0) * S, (y1 - y0) * S
    img = Image.new('RGB', (W * len(cols), (H + 18) * len(ks)), (15, 15, 15)); dr = ImageDraw.Draw(img)
    for r, k in enumerate(ks):
        for j, (v, o, lab) in enumerate(cols):
            p = (2 * k + o) % (2 * n); im = Image.fromarray(Lf(v, p)[y0:y1, x0:x1], 'RGBA').resize((W, H), Image.NEAREST)
            t = Image.new('RGB', (W, H), (40, 44, 38)); t.paste(im, (0, 0), im); img.paste(t, (j * W, r * (H + 18) + 18))
            dr.text((j * W + 4, r * (H + 18) + 3), f'{lab}  (k={k})', fill='white')
    img.save(OUT / f'zoom-EF-cycle{c}.png')

for c in range(5):
    d = OUT / f'cycle{c}'; n = len(meta['cycles'][c]['frames'])
    for bgname, bg in (('sombre', (40, 44, 38)), ('clair', (190, 186, 170))):
        tmp = d / f'sheetEF_{bgname}'; tmp.mkdir(exist_ok=True)
        labs = ('Q3m x2 15 fps (jeu)', 'D alpha proche 30', 'E fondu 0,5 30', 'F fondu t Topaz 30')
        for p in range(2 * n):
            ims = [np.array(Image.open(d / f'var_{v}' / f'p_{p:04d}.png')) for v in 'QDEF']
            H, W = ims[0].shape[:2]; s = 2
            img = Image.new('RGB', (4 * W * s, H * s + 22), (16, 16, 16)); dr = ImageDraw.Draw(img)
            for j, (im, lab) in enumerate(zip(ims, labs)):
                t = Image.new('RGB', (W * s, H * s), bg); x = Image.fromarray(im, 'RGBA').resize((W * s, H * s), Image.NEAREST)
                t.paste(x, (0, 0), x); img.paste(t, (j * W * s, 22)); dr.text((j * W * s + 6, 5), lab, fill='white')
            img.save(tmp / f's_{p:04d}.png')
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-stream_loop', '7', '-framerate', '30',
                        '-i', str(tmp / 's_%04d.png'), '-c:v', 'libx264', '-crf', '10', '-pix_fmt', 'yuv420p',
                        str(OUT / f'compare-EF-cycle{c}-{bgname}.mp4')], check=True)
print('ok')
