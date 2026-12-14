"""Test hors jeu : interpolation Apollo-8 15->30 fps de la marche MGO1WK (Q3m V7 x2).

Lecture seule sur le projet ; toutes les sorties restent dans ce dossier.
  extract : decode les frames Q3m x2, canevas commun, entrees Topaz RGB + alpha
  topaz   : tvai_fi apo-8 fps=30 (meme filtre que run_animation_upscale_30fps_v2.py)
  build   : variantes A/B/C + planches de comparaison
"""
import json, subprocess, sys, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

ROOT = Path(r'G:/AI/BG2_Upscale')
GEN = ROOT / 'docs/measurements/q3m-icewind-full-x2-20261006-v1'
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
RESREF, ANIM = 'MGO1WK', '0xE400'
TVAI = Path('C:/Program Files/Topaz Labs LLC/Topaz Video AI/ffmpeg.exe')
TVAI_MODELS = 'C:/ProgramData/Topaz Labs LLC/Topaz Video AI/models'
MIN_CANVAS = 160
load = lambda p: json.loads(p.read_text(encoding='utf-8-sig'))


def load_resource():
    from q3m_family_witnesses import source_plan
    import palette_partner_registry as leaves
    import run_creature_sprite_x2 as registry
    prod = load(GEN / 'production.json'); output = ROOT / prod['pack_directory']
    cat = registry.read_sealed_catalog_index(output / 'CreatureSprites-XN.catalog', prod['pack']['catalog_sha256'])
    routes = {(r['animation_id'], r['resref']): r for r in cat['directory']}
    resources, works, _ = source_plan(GEN / 'selection.json', 'monster_icewind')
    res = next(r for r in resources if r['resref'] == RESREF)
    shard = cat['shards'][routes[(ANIM, RESREF)]['shard_index']]
    leaf = leaves.inspect(output / Path(shard['registry']).name, include_frames=True)['resources'][0]
    return res, leaf, works


def palette_of(profile):
    pal = np.column_stack((profile.fitting[0], np.full(256, 255, np.uint8)))
    pal[0] = 0; pal[1, 3] = 127
    return pal


def extract():
    res, leaf, works = load_resource()
    prof = res['profile']; pal = palette_of(prof)
    np.save(OUT / 'palette.npy', pal)
    # table des couleurs representables par le runtime (I,F) pour la reprojection
    ii, ff = np.meshgrid(np.arange(2, 256, dtype=np.uint8), np.arange(8, dtype=np.uint8), indexing='ij')
    ii, ff = ii.reshape(1, -1), ff.reshape(1, -1)
    keep = []
    for k in range(ii.shape[1]):
        try:
            keep.append(prof.decode(ii[:, k:k+1], ff[:, k:k+1], pal)[0, 0])
        except Exception:
            pass
    table = np.unique(np.array([c for c in keep if c[3] == 255])[:, :3], axis=0)
    np.save(OUT / 'representable_rgb.npy', table)
    meta = {'resref': RESREF, 'cycles': []}
    for c, cycle in enumerate(res['cycles']):
        frames = []
        for fi in cycle:
            f = leaf['frames'][fi]; w, h, cx, cy, _ = f['geometry']
            rgba = prof.decode(f['I'], f['F'], pal)
            nat = prof.decode(works[res['frames'][fi]['key']]['frame'].indices,
                              np.zeros_like(works[res['frames'][fi]['key']]['frame'].indices), pal)
            frames.append((fi, w, h, cx, cy, rgba, nat))
        x0 = min(-2 * cx for _, w, h, cx, cy, *_ in frames); y0 = min(-2 * cy for _, w, h, cx, cy, *_ in frames)
        x1 = max(2 * (w - cx) for _, w, h, cx, cy, *_ in frames); y1 = max(2 * (h - cy) for _, w, h, cx, cy, *_ in frames)
        W, H = x1 - x0, y1 - y0
        CW, CH = max(MIN_CANVAS, W + 48), max(MIN_CANVAS, H + 48)
        CW += CW % 2; CH += CH % 2
        ox, oy = (CW - W) // 2 - x0, (CH - H) // 2 - y0  # position de l'ancre dans le canevas
        d = OUT / f'cycle{c}'; (d / 'rgba').mkdir(parents=True, exist_ok=True)
        (d / 'in_rgb').mkdir(exist_ok=True); (d / 'in_alpha').mkdir(exist_ok=True); (d / 'native').mkdir(exist_ok=True)
        stack = []
        for n, (fi, w, h, cx, cy, rgba, nat) in enumerate(frames):
            can = np.zeros((CH, CW, 4), np.uint8)
            px, py = ox - 2 * cx, oy - 2 * cy
            can[py:py + 2 * h, px:px + 2 * w] = rgba
            natc = np.zeros_like(can)
            natc[py:py + 2 * h, px:px + 2 * w] = np.repeat(np.repeat(nat, 2, 0), 2, 1)
            Image.fromarray(can, 'RGBA').save(d / 'rgba' / f'f_{n:04d}.png')
            Image.fromarray(natc, 'RGBA').save(d / 'native' / f'f_{n:04d}.png')
            stack.append(can)
        # boucle fermee : premiere pose ajoutee en fin
        for n, can in enumerate(stack + [stack[0]]):
            a = can[..., 3]; opaque = a > 0
            idx = ndimage.distance_transform_edt(~opaque, return_distances=False, return_indices=True)
            rgb = can[..., :3][idx[0], idx[1]]  # nearest-opaque-dilate
            Image.fromarray(rgb, 'RGB').save(d / 'in_rgb' / f'in_{n:04d}.png')
            Image.fromarray(np.dstack([a] * 3), 'RGB').save(d / 'in_alpha' / f'in_{n:04d}.png')
        meta['cycles'].append({'cycle': c, 'frames': [f[0] for f in frames], 'canvas': [CW, CH],
                               'anchor': [int(ox), int(oy)], 'union': [int(W), int(H)]})
    (OUT / 'meta.json').write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))


def topaz(cycles):
    env = dict(os.environ, TVAI_MODEL_DIR=TVAI_MODELS, TVAI_MODEL_DATA_DIR=TVAI_MODELS)
    flt = 'tvai_fi=model=apo-8:fps=30:rdt=-0.01:device=-2'
    for c in cycles:
        d = OUT / f'cycle{c}'
        for kind in ('rgb', 'alpha'):
            (d / f'out_{kind}').mkdir(exist_ok=True)
            subprocess.run([str(TVAI), '-hide_banner', '-loglevel', 'error', '-y', '-framerate', '15',
                            '-i', str(d / f'in_{kind}' / 'in_%04d.png'), '-vf', flt, '-pix_fmt', 'rgb24',
                            str(d / f'out_{kind}' / 'out_%04d.png')], check=True, env=env)
            print(c, kind, len(list((d / f'out_{kind}').glob('*.png'))), flush=True)


def to_oklab(rgb):
    c = rgb.astype(np.float64) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    l = c @ np.array([[0.4122214708, 0.2119034982, 0.0883024619], [0.5363325363, 0.6806995451, 0.2817188376], [0.0514459929, 0.1073970566, 0.6299787055]])
    l = np.cbrt(l)
    return l @ np.array([[0.2104542553, 1.9779984951, 0.0259040371], [0.7936177850, -2.4285922050, 0.7827717662], [-0.0040720468, 0.4505937099, -0.8086757660]])


def requant(rgb, table_lab, table):
    flat = to_oklab(rgb.reshape(-1, 3))
    out = np.empty((flat.shape[0], 3), np.uint8)
    for s in range(0, len(flat), 4096):
        dd = ((flat[s:s + 4096, None, :] - table_lab[None]) ** 2).sum(-1)
        out[s:s + 4096] = table[dd.argmin(1)]
    return out.reshape(rgb.shape)


def build(cycles):
    pal = np.load(OUT / 'palette.npy'); table = np.load(OUT / 'representable_rgb.npy'); tlab = to_oklab(table)
    shadow = pal[1, :3]
    meta = load(OUT / 'meta.json')
    for c in cycles:
        d = OUT / f'cycle{c}'; n = len(meta['cycles'][c]['frames'])
        src = [np.array(Image.open(d / 'rgba' / f'f_{k:04d}.png')) for k in range(n)]
        nat = [np.array(Image.open(d / 'native' / f'f_{k:04d}.png')) for k in range(n)]
        orgb = sorted((d / 'out_rgb').glob('*.png')); oal = sorted((d / 'out_alpha').glob('*.png'))
        assert len(orgb) >= 2 * n and len(oal) >= 2 * n, (len(orgb), len(oal))
        variants = {k: [] for k in ('N', 'Q', 'A', 'B', 'C')}
        for p in range(2 * n):
            k = p // 2
            variants['N'].append(nat[k]); variants['Q'].append(src[k])
            if p % 2 == 0:  # ancre : frame native exacte (comme la recette)
                for v in 'ABC': variants[v].append(src[k])
                continue
            rgb = np.array(Image.open(orgb[p]).convert('RGB'))
            al = np.array(Image.open(oal[p]).convert('L'))
            a_left = src[k][..., 3]
            A = np.dstack([rgb, a_left]); variants['A'].append(A)
            rq = requant(rgb, tlab, table)
            B = np.dstack([np.where((a_left == 127)[..., None], shadow, rq), a_left]); variants['B'].append(B)
            ac = np.where(al >= 192, 255, np.where(al >= 64, 127, 0)).astype(np.uint8)
            C = np.dstack([np.where((ac == 127)[..., None], shadow, rq), ac]); variants['C'].append(C)
        for v, seq in variants.items():
            (d / f'var_{v}').mkdir(exist_ok=True)
            for p, im in enumerate(seq):
                Image.fromarray(im.astype(np.uint8), 'RGBA').save(d / f'var_{v}' / f'p_{p:04d}.png')
        sheet(c, d, variants, n)


LABELS = {'N': 'Natif x2 nearest 15', 'Q': 'Q3m x2 15 fps (jeu)', 'A': 'A recette (alpha gauche)',
          'B': 'B A + palette runtime', 'C': 'C B + alpha Topaz'}


def sheet(c, d, variants, n):
    order = ['Q', 'A', 'B', 'C']; s = 2
    H, W = variants['Q'][0].shape[:2]
    for bgname, bg in (('sombre', (40, 44, 38)), ('clair', (190, 186, 170))):
        frames = []
        for p in range(2 * n):
            img = Image.new('RGB', (len(order) * W * s, H * s + 22), (16, 16, 16)); dr = ImageDraw.Draw(img)
            for j, v in enumerate(order):
                tile = Image.new('RGB', (W * s, H * s), bg)
                im = Image.fromarray(variants[v][p].astype(np.uint8), 'RGBA').resize((W * s, H * s), Image.NEAREST)
                tile.paste(im, (0, 0), im); img.paste(tile, (j * W * s, 22))
                dr.text((j * W * s + 6, 5), LABELS[v] + ('' if v == 'Q' else ' 30 fps'), fill='white')
            dr.text((len(order) * W * s - 70, 5), f'phase {p:02d}' + (' *' if p % 2 else ''), fill='yellow')
            frames.append(img)
        mp4 = OUT / f'compare-cycle{c}-{bgname}.mp4'
        tmp = d / f'sheet_{bgname}'; tmp.mkdir(exist_ok=True)
        for p, im in enumerate(frames): im.save(tmp / f's_{p:04d}.png')
        subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-stream_loop', '7', '-framerate', '30',
                        '-i', str(tmp / 's_%04d.png'), '-c:v', 'libx264', '-crf', '10', '-pix_fmt', 'yuv420p', str(mp4)], check=True)
        frames[0].save(OUT / f'compare-cycle{c}-{bgname}.gif', save_all=True, append_images=frames[1:],
                       duration=33, loop=0, disposal=2)
        # planche fixe : toutes les phases intermediaires, variantes en lignes
        cols = n; th = 4
        st = Image.new('RGB', (cols * W * 2, len(order) * H * 2 + 20 * len(order)), (16, 16, 16)); dr = ImageDraw.Draw(st)
        for j, v in enumerate(order):
            y = j * (H * 2 + 20); dr.text((4, y + 4), LABELS[v] + ' - phases impaires (intermediaires)' if v != 'Q' else 'Q3m natif - frames sources', fill='white')
            for k in range(n):
                p = 2 * k + (0 if v == 'Q' else 1)
                tile = Image.new('RGB', (W * 2, H * 2), bg)
                im = Image.fromarray(variants[v][p].astype(np.uint8), 'RGBA').resize((W * 2, H * 2), Image.NEAREST)
                tile.paste(im, (0, 0), im); st.paste(tile, (k * W * 2, y + 20))
        st.save(OUT / f'phases-cycle{c}-{bgname}.png')


if __name__ == '__main__':
    step = sys.argv[1]; cycles = [int(x) for x in sys.argv[2:]] or [0, 1, 2, 3, 4]
    {'extract': lambda: extract(), 'topaz': lambda: topaz(cycles), 'build': lambda: build(cycles)}[step]()
