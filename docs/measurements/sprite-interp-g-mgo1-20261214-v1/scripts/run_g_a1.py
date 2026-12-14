"""Test hors jeu de la variante G sur un cycle non boucle (MGO1A1, attaque).

G : RGB Topaz apo-8 reprojete sur les couleurs runtime ; corps = fondu SDF t=0,5 des deux
silhouettes natives ; ombre = classe 127 de la frame native la plus proche du contenu Topaz.
Cycle non boucle : aucune frame de fermeture, pas de transition derniere -> premiere.
Lecture seule sur le projet ; sorties dans ce dossier.
  python run_g.py extract | topaz | build
"""
import json, os, subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'sprite-interp-test-mgo1wk-20261214'))
import interp_test as base  # noqa: E402  (helpers : load_resource, palette_of, to_oklab, requant)

RESREF = 'MGO1A1'; LOOP = False
base.RESREF = RESREF
MIN_CANVAS = 160
TVAI = base.TVAI; TVAI_MODELS = base.TVAI_MODELS
sdf = lambda m: ndimage.distance_transform_edt(~m) - ndimage.distance_transform_edt(m)


def extract():
    res, leaf, works = base.load_resource()
    prof = res['profile']; pal = base.palette_of(prof)
    np.save(HERE / 'palette.npy', pal)
    np.save(HERE / 'representable_rgb.npy', np.load(base.OUT / 'representable_rgb.npy'))  # meme profil MGO1
    meta = {'resref': RESREF, 'loop': LOOP, 'cycles': []}
    for c, cycle in enumerate(res['cycles']):
        fr = []
        for fi in cycle:
            f = leaf['frames'][fi]; w, h, cx, cy, _ = f['geometry']
            fr.append((w, h, cx, cy, prof.decode(f['I'], f['F'], pal)))
        x0 = min(-2 * cx for w, h, cx, cy, _ in fr); y0 = min(-2 * cy for w, h, cx, cy, _ in fr)
        x1 = max(2 * (w - cx) for w, h, cx, cy, _ in fr); y1 = max(2 * (h - cy) for w, h, cx, cy, _ in fr)
        W, H = x1 - x0, y1 - y0
        CW, CH = max(MIN_CANVAS, W + 48), max(MIN_CANVAS, H + 48); CW += CW % 2; CH += CH % 2
        ox, oy = (CW - W) // 2 - x0, (CH - H) // 2 - y0
        d = HERE / f'cycle{c}'
        for s in ('rgba', 'in_rgb'): (d / s).mkdir(parents=True, exist_ok=True)
        for n, (w, h, cx, cy, rgba) in enumerate(fr):
            can = np.zeros((CH, CW, 4), np.uint8); px, py = ox - 2 * cx, oy - 2 * cy
            can[py:py + 2 * h, px:px + 2 * w] = rgba
            Image.fromarray(can, 'RGBA').save(d / 'rgba' / f'f_{n:04d}.png')
            op = can[..., 3] > 0
            idx = ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
            Image.fromarray(can[..., :3][idx[0], idx[1]], 'RGB').save(d / 'in_rgb' / f'in_{n:04d}.png')
        meta['cycles'].append({'cycle': c, 'frames': list(cycle), 'canvas': [int(CW), int(CH)], 'union': [int(W), int(H)]})
    (HERE / 'meta.json').write_text(json.dumps(meta, indent=1)); print(json.dumps(meta))


def topaz():
    env = dict(os.environ, TVAI_MODEL_DIR=TVAI_MODELS, TVAI_MODEL_DATA_DIR=TVAI_MODELS)
    for c in range(5):
        d = HERE / f'cycle{c}'; (d / 'out_rgb').mkdir(exist_ok=True)
        subprocess.run([str(TVAI), '-hide_banner', '-loglevel', 'error', '-y', '-framerate', '15',
                        '-i', str(d / 'in_rgb' / 'in_%04d.png'), '-vf', 'tvai_fi=model=apo-8:fps=30:rdt=-0.01:device=-2',
                        '-pix_fmt', 'rgb24', str(d / 'out_rgb' / 'out_%04d.png')], check=True, env=env)
        print(c, len(list((d / 'out_rgb').glob('*.png'))), flush=True)


def build():
    pal = np.load(HERE / 'palette.npy'); table = np.load(HERE / 'representable_rgb.npy'); tlab = base.to_oklab(table)
    shadow = pal[1, :3]; meta = json.loads((HERE / 'meta.json').read_text()); report = {}
    for c in range(5):
        d = HERE / f'cycle{c}'; n = len(meta['cycles'][c]['frames'])
        src = [np.array(Image.open(d / 'rgba' / f'f_{k:04d}.png')) for k in range(n)]
        orgb = sorted((d / 'out_rgb').glob('*.png'))
        assert len(orgb) >= 2 * n - 1, len(orgb)
        anchors = [float(np.abs(np.asarray(Image.open(orgb[2 * k]).convert('RGB'), float)
                                - np.asarray(Image.open(d / 'in_rgb' / f'in_{k:04d}.png'), float)).mean()) for k in range(n)]
        (d / 'var_Q').mkdir(exist_ok=True); (d / 'var_G').mkdir(exist_ok=True); picks = []
        for p in range(2 * n - 1):  # pas de phase apres la derniere frame (cycle non boucle)
            k = p // 2
            Image.fromarray(src[k], 'RGBA').save(d / 'var_Q' / f'p_{p:04d}.png')
            if p % 2 == 0:
                out = src[k]
            else:
                L, R = src[k], src[k + 1]
                rgb = np.array(Image.open(orgb[p]).convert('RGB'))
                m = (L[..., 3] > 0) | (R[..., 3] > 0); lab = base.to_oklab(rgb[m])
                eL = float(np.sqrt(((lab - base.to_oklab(L[..., :3][m])) ** 2).sum(-1)).mean())
                eR = float(np.sqrt(((lab - base.to_oklab(R[..., :3][m])) ** 2).sum(-1)).mean())
                side = R if eR < eL else L; picks.append('R' if eR < eL else 'L')
                rq = base.requant(rgb, tlab, table)
                body = (0.5 * sdf(L[..., 3] == 255) + 0.5 * sdf(R[..., 3] == 255)) < 0
                shad = (side[..., 3] == 127) & ~body
                a = np.where(body, 255, np.where(shad, 127, 0)).astype(np.uint8)
                out = np.dstack([np.where(shad[..., None], shadow, rq), a]).astype(np.uint8)
            Image.fromarray(out, 'RGBA').save(d / 'var_G' / f'p_{p:04d}.png')
        report[c] = {'picks': ''.join(picks), 'anchor_mae_max': round(max(anchors), 3)}
        print(c, report[c], flush=True)
    (HERE / 'build-report.json').write_text(json.dumps(report, indent=1))
    review(meta)


def review(meta):
    bgs = (('sombre', (40, 44, 38)), ('clair', (190, 186, 170)))
    for c in range(5):
        d = HERE / f'cycle{c}'; n = len(meta['cycles'][c]['frames']); P = 2 * n - 1
        q = [np.array(Image.open(d / 'var_Q' / f'p_{2 * k:04d}.png')) for k in range(n)]
        al = np.any([x[..., 3] > 0 for x in q], 0); ys, xs = np.where(al)
        y0, y1, x0, x1 = max(ys.min() - 4, 0), ys.max() + 5, max(xs.min() - 4, 0), xs.max() + 5
        # video : Q3m 15 fps | G 30 fps, maintien 0,5 s en fin de cycle
        for bgname, bg in bgs:
            tmp = d / f'sheet_{bgname}'; tmp.mkdir(exist_ok=True); s = 3
            W, H = (x1 - x0) * s, (y1 - y0) * s; idx = 0
            for p in list(range(P)) + [P - 1] * 15:
                img = Image.new('RGB', (2 * W, H + 22), (16, 16, 16)); dr = ImageDraw.Draw(img)
                for j, (v, lab) in enumerate((('Q', 'Q3m x2 15 fps (jeu)'), ('G', 'G hybride 30 fps'))):
                    im = Image.fromarray(np.array(Image.open(d / f'var_{v}' / f'p_{p:04d}.png'))[y0:y1, x0:x1], 'RGBA').resize((W, H), Image.NEAREST)
                    t = Image.new('RGB', (W, H), bg); t.paste(im, (0, 0), im); img.paste(t, (j * W, 22))
                    dr.text((j * W + 6, 5), lab, fill='white')
                dr.text((2 * W - 80, 5), f'phase {p:02d}' + (' *' if p % 2 else ''), fill='yellow')
                img.save(tmp / f's_{idx:04d}.png'); idx += 1
            subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-stream_loop', '5', '-framerate', '30',
                            '-i', str(tmp / 's_%04d.png'), '-c:v', 'libx264', '-crf', '10', '-pix_fmt', 'yuv420p',
                            str(HERE / f'compare-G-{RESREF}-cycle{c}-{bgname}.mp4')], check=True)
        # zoom x4 : 4 transitions les plus mobiles, source k | G | source k+1
        diff = [(np.abs(q[k].astype(int) - q[k + 1].astype(int)).sum(-1) > 40).sum() for k in range(n - 1)]
        ks = sorted(np.argsort(diff)[-4:]); S = 4; W, H = (x1 - x0) * S, (y1 - y0) * S
        img = Image.new('RGB', (3 * W, (H + 18) * len(ks)), (15, 15, 15)); dr = ImageDraw.Draw(img)
        for r, k in enumerate(ks):
            for j, (v, p, lab) in enumerate((('Q', 2 * k, 'source k'), ('G', 2 * k + 1, 'G hybride'), ('Q', 2 * k + 2, 'source k+1'))):
                im = Image.fromarray(np.array(Image.open(d / f'var_{v}' / f'p_{p:04d}.png'))[y0:y1, x0:x1], 'RGBA').resize((W, H), Image.NEAREST)
                t = Image.new('RGB', (W, H), (40, 44, 38)); t.paste(im, (0, 0), im); img.paste(t, (j * W, r * (H + 18) + 18))
                dr.text((j * W + 4, r * (H + 18) + 3), f'{lab}  (k={k}, diff={diff[k]})', fill='white')
        img.save(HERE / f'zoom-G-{RESREF}-cycle{c}.png')


if __name__ == '__main__':
    {'extract': extract, 'topaz': topaz, 'build': build}[sys.argv[1]]()
