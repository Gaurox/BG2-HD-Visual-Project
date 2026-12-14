"""Variante D : RGB Topaz reprojete palette runtime + alpha de la frame native la plus proche.

Proximite = erreur OKLab moyenne entre le RGB Topaz et chaque frame native (gauche/droite),
mesuree sur l'union de leurs silhouettes. Reutilise les sorties Topaz et la variante B existantes.
"""
import sys, json, subprocess
import numpy as np
from PIL import Image, ImageDraw
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from interp_test import OUT, to_oklab, requant

pal = np.load(OUT / 'palette.npy'); table = np.load(OUT / 'representable_rgb.npy'); tlab = to_oklab(table)
shadow = pal[1, :3]
meta = json.loads((OUT / 'meta.json').read_text())
report = {}
for c in range(5):
    d = OUT / f'cycle{c}'; n = len(meta['cycles'][c]['frames'])
    src = [np.array(Image.open(d / 'rgba' / f'f_{k:04d}.png')) for k in range(n)]
    orgb = sorted((d / 'out_rgb').glob('*.png'))
    (d / 'var_D').mkdir(exist_ok=True); picks = []
    for p in range(2 * n):
        k = p // 2
        if p % 2 == 0:
            out = src[k]
        else:
            L, R = src[k], src[(k + 1) % n]
            rgb = np.array(Image.open(orgb[p]).convert('RGB'))
            m = (L[..., 3] > 0) | (R[..., 3] > 0)
            lab = to_oklab(rgb[m])
            eL = np.sqrt(((lab - to_oklab(L[..., :3][m])) ** 2).sum(-1)).mean()
            eR = np.sqrt(((lab - to_oklab(R[..., :3][m])) ** 2).sum(-1)).mean()
            side = 'R' if eR < eL else 'L'; a = (R if side == 'R' else L)[..., 3]
            rq = requant(rgb, tlab, table)
            out = np.dstack([np.where((a == 127)[..., None], shadow, rq), a]).astype(np.uint8)
            picks.append({'k': k, 'side': side, 'err_left': round(float(eL), 4), 'err_right': round(float(eR), 4)})
        Image.fromarray(out, 'RGBA').save(d / 'var_D' / f'p_{p:04d}.png')
    report[c] = picks
    print(c, ''.join(x['side'] for x in picks),
          'marge mediane %.3f' % np.median([abs(x['err_left'] - x['err_right']) / max(x['err_left'], x['err_right']) for x in picks]))
(OUT / 'variant_d_picks.json').write_text(json.dumps(report, indent=1))

# zooms : source k | B (alpha gauche) | D (alpha le plus proche) | source k+1
for c in (0, 2, 4):
    L = lambda v, p: np.array(Image.open(OUT / f'cycle{c}/var_{v}/p_{p:04d}.png'))
    n = len(list((OUT / f'cycle{c}/var_Q').glob('*.png'))) // 2
    q = [L('Q', 2 * k) for k in range(n)]
    diff = [(np.abs(q[k].astype(int) - q[(k + 1) % n].astype(int)).sum(-1) > 40).sum() for k in range(n)]
    ks = sorted(np.argsort(diff)[-3:])
    al = np.any([x[..., 3] > 0 for x in q], 0); ys, xs = np.where(al)
    y0, y1, x0, x1 = ys.min() - 2, ys.max() + 3, xs.min() - 2, xs.max() + 3
    S = 4; cols = [('Q', 0, 'source k'), ('B', 1, 'B alpha gauche'), ('D', 1, 'D alpha le plus proche'), ('Q', 2, 'source k+1')]
    W, H = (x1 - x0) * S, (y1 - y0) * S
    img = Image.new('RGB', (W * len(cols), (H + 18) * len(ks)), (15, 15, 15)); dr = ImageDraw.Draw(img)
    for r, k in enumerate(ks):
        side = report[c][k]['side']
        for j, (v, o, lab) in enumerate(cols):
            p = (2 * k + o) % (2 * n); im = Image.fromarray(L(v, p)[y0:y1, x0:x1], 'RGBA').resize((W, H), Image.NEAREST)
            t = Image.new('RGB', (W, H), (40, 44, 38)); t.paste(im, (0, 0), im); img.paste(t, (j * W, r * (H + 18) + 18))
            dr.text((j * W + 4, r * (H + 18) + 3), f'{lab}' + (f' [{side}]' if v == 'D' else '') + f'  (k={k})', fill='white')
    img.save(OUT / f'zoom-D-cycle{c}.png')

# videos 30 fps : Q3m 15 | B | D, fond sombre et clair
for c in range(5):
    d = OUT / f'cycle{c}'; n = len(meta['cycles'][c]['frames'])
    for bgname, bg in (('sombre', (40, 44, 38)), ('clair', (190, 186, 170))):
        tmp = d / f'sheetD_{bgname}'; tmp.mkdir(exist_ok=True); frames = []
        for p in range(2 * n):
            ims = [np.array(Image.open(d / f'var_{v}' / f'p_{p:04d}.png')) for v in 'QBD']
            H, W = ims[0].shape[:2]; s = 2
            img = Image.new('RGB', (3 * W * s, H * s + 22), (16, 16, 16)); dr = ImageDraw.Draw(img)
            for j, (im, lab) in enumerate(zip(ims, ('Q3m x2 15 fps (jeu)', 'B alpha gauche 30 fps', 'D alpha proche 30 fps'))):
                t = Image.new('RGB', (W * s, H * s), bg); x = Image.fromarray(im, 'RGBA').resize((W * s, H * s), Image.NEAREST)
                t.paste(x, (0, 0), x); img.paste(t, (j * W * s, 22)); dr.text((j * W * s + 6, 5), lab, fill='white')
            img.save(tmp / f's_{p:04d}.png'); frames.append(img)
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-stream_loop', '7', '-framerate', '30',
                        '-i', str(tmp / 's_%04d.png'), '-c:v', 'libx264', '-crf', '10', '-pix_fmt', 'yuv420p',
                        str(OUT / f'compare-D-cycle{c}-{bgname}.mp4')], check=True)
print('ok')
