"""30 fps creature sprites, recipe G on installed V10 shards (prototype 2026-12-14).

Input : a sealed CreatureSprites-XN.catalog + its shard folder (IEECSZN V10, natives as
installed: xBR x2 raw without fraction, or Q3m with fraction - detected per resource).
Palette (automatic, no family plan):
  kind 0 (monsters)   BAM palette from the xBR production index (resources.palette_bgra, matched
                      on resref + canonical sha = shard source_sha256); resources absent from it
                      (e.g. MTROINV) fall back to the all-creature source plan (q3m-source-work-plan.json)
  kind 1 (characters) REF palette (ordinal 0) of the playable work plan (sprite/index/palette-work-plan.json)
  index 0 -> alpha 0, index 1 (shadow) -> alpha 127, others 255.
Loops: closing transition (last slot -> slot 0) only for owner 2 (monster_icewind) actions
WK/SC/SD/TW; every other cycle gets no closing intermediate (safe rule, no engine knowledge).
Output (--out, fresh folder):
  shards/CreatureSprites-XN-<SHA>.registry  V10 leaves: natives unchanged + intermediates,
                                            cycles = N native + N annex tables + marker
  CreatureSprites-XN.catalog                parent catalog, only the rebuilt shards change
  probe-oracle.txt                          rows for iee_creature_interpolation_probe
  work/<animation>/                         Topaz input/output PNG (one call per animation)
  report.json                               rewritten after each animation (resume: --reuse-topaz)
Doc: sprite/INTERPOLATION_30FPS.md (section "Prototype en jeu").

python creature_interp_30fps.py --animation 0xE400 [0x7300 ...] --out <dir> [--catalog C] [--shards D] [--reuse-topaz]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
import zlib
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import palette_compact_registry as compact  # noqa: E402
import palette_partner_registry as leaves  # noqa: E402
import run_creature_sprite_x2 as registry  # noqa: E402
from workspace_paths import get_path  # noqa: E402

NONE, MARKER = 0xFFFF, 0xF30F
TVAI = Path('C:/Program Files/Topaz Labs LLC/Topaz Video AI/ffmpeg.exe')
TVAI_MODELS = 'C:/ProgramData/Topaz Labs LLC/Topaz Video AI/models'
TVAI_FILTER = 'tvai_fi=model=apo-8:fps=30:rdt=-0.01:device=-2'
MIN_CANVAS, MARGIN = 160, 48
XBR_INDEX = ROOT / 'output/creatures-xbr2-sans-q3m-20261207-v1/index.sqlite'
CHARACTER_PLAN = ROOT / 'sprite/index/palette-work-plan.json'
SOURCE_PLAN = ROOT / 'sprite/index/q3m-source-work-plan.json'
ICEWIND_OWNER, ICEWIND_LOOPING = 2, ('WK', 'SC', 'SD', 'TW')
EXCLUDED_OWNERS = {4: 'monster_quadrant (spatial pieces)', 5: 'multi_new (spatial pieces)'}


def to_oklab(rgb):
    c = rgb.astype(np.float64) / 255
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    lms = np.cbrt(c @ np.array([[0.4122214708, 0.2119034982, 0.0883024619],
                                [0.5363325363, 0.6806995451, 0.2817188376],
                                [0.0514459929, 0.1073970566, 0.6299787055]]))
    return lms @ np.array([[0.2104542553, 1.9779984951, 0.0259040371],
                           [0.7936177850, -2.4285922050, 0.7827717662],
                           [-0.0040720468, 0.4505937099, -0.8086757660]])


def sdf(mask):
    return ndimage.distance_transform_edt(~mask) - ndimage.distance_transform_edt(mask)


def file_info(raw):
    return hashlib.sha256(raw).hexdigest().upper(), zlib.crc32(raw) & 0xffffffff, len(raw)


def candidates(profile, pal, fraction):
    """(I, code) pairs of material class and their runtime colour. Without fraction: code 0 only."""
    I, C = [], []
    for i in np.where(profile.classes >= (3 if profile.kind == 0 else 4))[0]:  # special classes never created
        I.append(i); C.append(0)
        if fraction:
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


def frame_from_canvas(Ip, Cp, left, ox, oy, profile):
    """Crop the canvas into the x2 rectangle of the left native frame (engine draws native size)."""
    lw, lh, lcx, lcy, _ = left['geometry']
    px, py = ox - 2 * lcx, oy - 2 * lcy
    total = int((Ip > 0).sum())
    I = np.zeros((2 * lh, 2 * lw), np.uint8); C = np.zeros_like(I)
    H, W = Ip.shape
    sx0, sy0, sx1, sy1 = max(0, px), max(0, py), min(W, px + 2 * lw), min(H, py + 2 * lh)
    if sx1 > sx0 and sy1 > sy0:
        I[sy0 - py:sy1 - py, sx0 - px:sx1 - px] = Ip[sy0:sy1, sx0:sx1]
        C[sy0 - py:sy1 - py, sx0 - px:sx1 - px] = Cp[sy0:sy1, sx0:sx1]
    C[I == 0] = 0
    kept = int((I > 0).sum())
    if not kept: return None, kept, total
    return dict(geometry=(lw, lh, lcx, lcy, 0), I=I, F=C, guide=I.copy(), dep=profile.dependencies(I, C),
                representatives=representatives(I, lw, lh)), kept, total


def run_topaz(src, dst, count):
    dst.mkdir(parents=True, exist_ok=True)
    out = sorted(dst.glob('out_*.png'))
    if out and len(out) >= 2 * count - 2: return out, True
    env = dict(os.environ, TVAI_MODEL_DIR=TVAI_MODELS, TVAI_MODEL_DATA_DIR=TVAI_MODELS)
    subprocess.run([str(TVAI), '-hide_banner', '-loglevel', 'error', '-y', '-framerate', '15',
                    '-i', str(src / 'in_%05d.png'), '-vf', TVAI_FILTER, '-pix_fmt', 'rgb24',
                    str(dst / 'out_%05d.png')], check=True, env=env, stderr=subprocess.DEVNULL)
    return sorted(dst.glob('out_*.png')), False


class Palettes:
    """Decoding palettes without a family plan (see module docstring)."""
    def __init__(self):
        self.xbr = sqlite3.connect(f'file:{XBR_INDEX.as_posix()}?mode=ro', uri=True)
        source = json.loads(SOURCE_PLAN.read_text(encoding='utf-8'))  # fallback: resources absent from the xBR index
        self.source = sqlite3.connect(f"file:{(ROOT / source['path']).as_posix()}?mode=ro", uri=True)
        pointer = json.loads(CHARACTER_PLAN.read_text(encoding='utf-8'))
        plan = sqlite3.connect(f"file:{(ROOT / pointer['path']).as_posix()}?mode=ro", uri=True)
        row = plan.execute('SELECT rgb_u8_256x3 FROM profile_palettes ORDER BY palette_ordinal LIMIT 1').fetchone()
        self.character = np.frombuffer(row[0], np.uint8).reshape(256, 3)

    def game_bam(self, ref, source_sha):
        """Last resort: the vanilla BAM of the game (override, then KEY/BIF), only if it is the source of the sheet."""
        import hashlib, zlib
        from run_creature_sprite_x2 import KeyIndex
        from workspace_paths import get_path
        game = Path(get_path('bg2ee_game_root', required=True))
        path = game / 'override' / f'{ref}.BAM'
        if path.exists():
            raw = path.read_bytes()
        else:
            if not hasattr(self, 'key'):
                self.key = KeyIndex(game); self.bams = self.key.resource_map(0x03E8)
            if ref not in self.bams: return []
            raw = self.key.resolve(self.bams[ref])[0]
        decoded = zlib.decompress(raw[12:]) if raw[:4] == b'BAMC' else raw
        if source_sha.lower() not in {hashlib.sha256(raw).hexdigest(), hashlib.sha256(decoded).hexdigest()}:
            raise ValueError(f'game BAM {ref} is not the sheet source {source_sha[:12]}')
        offset = int.from_bytes(decoded[16:20], 'little')
        return [(source_sha, decoded[offset:offset + 1024])]

    def get(self, ref, source_sha, kind):
        if kind == 1:
            rgb = self.character
        else:
            query = 'SELECT canonical_sha256, palette_bgra FROM resources WHERE resref=?'
            rows = self.xbr.execute(query, (ref,)).fetchall() or self.source.execute(query, (ref,)).fetchall()
            rows = [r for r in rows if r[0].lower() == source_sha.lower()] or rows
            if not rows: rows = self.game_bam(ref, source_sha)  # e.g. CSHD/SSHD shields of 0x6400/0x6404
            if not rows: raise ValueError(f'no BAM palette for {ref}')
            if len({r[1] for r in rows}) != 1: raise ValueError(f'ambiguous BAM palette for {ref}')
            rgb = np.frombuffer(rows[0][1], np.uint8).reshape(256, 4)[:, 2::-1]
        alpha = np.full(256, 255, np.uint8); alpha[0] = 0; alpha[1] = 127
        pal = np.column_stack((rgb, alpha)); pal[0] = 0  # transparent = black: enters the L/R OKLab side choice
        return pal


def load_resources(cat, shards_dir, animation, palettes, seen):
    tmp = Path(tempfile.mkdtemp(prefix='interp30-'))
    out = []
    for route in [r for r in cat['directory'] if r['animation_id'] == animation]:
        if route['shard_index'] in seen: continue  # shard shared with an animation already processed
        seen.add(route['shard_index'])
        ref = route['resref']; shard = cat['shards'][route['shard_index']]
        raw = (shards_dir / Path(shard['registry']).name).read_bytes()
        if file_info(raw) != (shard['sha256'], shard['crc32'], shard['registry_bytes']):
            raise ValueError(f'shard differs from catalog: {ref}')
        v7 = compact.expand(raw) if raw.startswith(compact.MAGIC) else raw
        leaf = tmp / f'{ref}.registry'; leaf.write_bytes(v7)
        info = leaves.inspect(leaf, include_frames=True); leaf.unlink()
        if info['resource_count'] != 1: raise ValueError(f'multi-resource shard: {ref}')
        res = info['resources'][0]; profile = res['profile']
        frames = [dict(f, guide=f['I'].copy(), dep=np.frombuffer(bytes(f['dep']), np.uint8).copy()) for f in res['frames']]
        out.append(dict(ref=ref, route=route, leaf=res, frames=frames, profile=profile,
                        pal=palettes.get(ref, res['source_sha256'], profile.kind),
                        fraction=any(f['F'].any() for f in frames)))
    tmp.rmdir()
    return out


def interpolate_animation(resources, owner, work, reuse):
    """Recipe G for one animation: one Topaz call, intermediates appended to r['frames'], tables returned."""
    jobs = []
    for r in resources:
        r['loop'] = owner == ICEWIND_OWNER and r['ref'][4:6] in ICEWIND_LOOPING
        for c, cycle in enumerate(r['leaf']['cycles']):
            if len(cycle) < 2 and not (r['loop'] and cycle): continue
            geo = [r['frames'][fi]['geometry'] for fi in cycle]
            if any(g[0] == 0 or g[1] == 0 for g in geo): continue  # empty native frames: leave cycle native
            if all(g[0] * g[1] <= 4 for g in geo): continue  # placeholder cycles (1x1 frames, e.g. MGLCG1 0-8)
            box = (min(-2 * g[2] for g in geo), min(-2 * g[3] for g in geo),
                   max(2 * (g[0] - g[2]) for g in geo), max(2 * (g[1] - g[3]) for g in geo))
            jobs.append(dict(r=r, c=c, cycle=list(cycle), loop=r['loop'], geo=geo, box=box))
    tables, stats = {}, {}
    if not jobs: return tables, stats, dict(input_frames=0)
    CW = max(MIN_CANVAS, max(j['box'][2] - j['box'][0] for j in jobs) + MARGIN); CW += CW % 2
    CH = max(MIN_CANVAS, max(j['box'][3] - j['box'][1] for j in jobs) + MARGIN); CH += CH % 2
    src = work / 'in'; src.mkdir(parents=True, exist_ok=True); g = 0
    # --reuse-topaz is only safe if the Topaz input sequence is the same (same jobs in the same order)
    layout = json.dumps([[j['r']['ref'], j['c'], j['cycle'], j['loop']] for j in jobs] + [[CW, CH]])
    stamp = work / 'jobs.json'
    if stamp.exists() and stamp.read_text(encoding='utf-8') != layout:
        if not reuse: raise RuntimeError(f'{work} holds another job layout; use a fresh --out')
        import shutil; shutil.rmtree(work / 'in'); shutil.rmtree(work / 'out', ignore_errors=True)
        src.mkdir(parents=True)
    stamp.write_text(layout, encoding='utf-8')

    def canvases(j):  # rebuilt on demand: keeping every canvas would not fit in RAM on large animations
        r = j['r']; ox, oy = j['anchor']; cans = []
        for fi, (w, h, cx, cy, _) in zip(j['cycle'], j['geo']):
            f = r['frames'][fi]; can = np.zeros((CH, CW, 4), np.uint8); px, py = ox - 2 * cx, oy - 2 * cy
            can[py:py + 2 * h, px:px + 2 * w] = r['profile'].decode(f['I'], f['F'], r['pal']); cans.append(can)
        return cans

    for j in jobs:
        x0, y0, x1, y1 = j['box']
        ox, oy = (CW - (x1 - x0)) // 2 - x0, (CH - (y1 - y0)) // 2 - y0; ox -= ox % 2; oy -= oy % 2
        j.update(anchor=(ox, oy), start=g)
        cans = canvases(j)
        for can in cans + ([cans[0]] if j['loop'] else []):
            op = can[..., 3] > 0
            rgb = can[..., :3]
            if op.any():
                idx = ndimage.distance_transform_edt(~op, return_distances=False, return_indices=True)
                rgb = rgb[idx[0], idx[1]]
            if not (reuse and (src / f'in_{g:05d}.png').exists()):
                Image.fromarray(np.ascontiguousarray(rgb), 'RGB').save(src / f'in_{g:05d}.png')
            g += 1
    t0 = time.perf_counter()
    topaz_out, reused = run_topaz(src, work / 'out', g)
    topaz = dict(input_frames=g, canvas=[CW, CH], seconds=round(time.perf_counter() - t0, 1), reused=reused)
    if len(topaz_out) < 2 * g - 2: raise RuntimeError(f'Topaz output {len(topaz_out)} < {2 * g - 2}')
    cand_cache = {}
    for j in jobs:
        r = j['r']; profile, pal = r['profile'], r['pal']
        key = (pal.tobytes(), profile.table.tobytes(), profile.kind, r['fraction'])
        if key not in cand_cache: cand_cache[key] = candidates(profile, pal, r['fraction'])
        Icand, Ccand, tree = cand_cache[key]
        st = stats.setdefault(r['ref'], dict(intermediates=0, empty=0, kept=0, total=0))
        cans = canvases(j); n = len(cans); ox, oy = j['anchor']
        table = [NONE] * n
        for k in range(n if j['loop'] else n - 1):
            L, R = cans[k], cans[(k + 1) % n]
            rgb = np.asarray(Image.open(topaz_out[2 * (j['start'] + k) + 1]).convert('RGB'))
            m = (L[..., 3] > 0) | (R[..., 3] > 0)
            if m.any():
                lab = to_oklab(rgb[m])
                eL = np.sqrt(((lab - to_oklab(L[..., :3][m])) ** 2).sum(-1)).mean()
                eR = np.sqrt(((lab - to_oklab(R[..., :3][m])) ** 2).sum(-1)).mean()
            else:
                eL = eR = 0.0
            side = R if eR < eL else L
            bL, bR = L[..., 3] == 255, R[..., 3] == 255
            body = ((0.5 * sdf(bL) + 0.5 * sdf(bR)) < 0) if (bL.any() or bR.any()) else bL
            Ip = np.zeros((CH, CW), np.uint8); Cp = np.zeros((CH, CW), np.uint8)
            Ip[(side[..., 3] == 127) & ~body] = 1
            if body.any():
                _, nn = tree.query(to_oklab(rgb[body])); Ip[body] = Icand[nn]; Cp[body] = Ccand[nn]
            new, kept, total = frame_from_canvas(Ip, Cp, r['frames'][j['cycle'][k]], ox, oy, profile)
            st['kept'] += kept; st['total'] += total
            if new is None: st['empty'] += 1; continue
            r['frames'].append(new); table[k] = len(r['frames']) - 1; st['intermediates'] += 1
        tables[(r['ref'], j['c'])] = table
    return tables, stats, topaz


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    game = get_path('bg2ee_game_root', required=True)
    cli.add_argument('--animation', required=True, nargs='+')
    cli.add_argument('--out', type=Path, required=True)
    cli.add_argument('--catalog', type=Path, default=game / 'iee-assets/creature-sprites/CreatureSprites-XN.catalog')
    cli.add_argument('--shards', type=Path, default=game / 'iee-assets/creature-sprites')
    cli.add_argument('--reuse-topaz', action='store_true', help='keep work/<animation>/out if it already exists')
    args = cli.parse_args()
    t_all = time.perf_counter(); out = args.out
    animations = ['0x%04X' % int(a, 16) for a in args.animation]
    (out / 'shards').mkdir(parents=True, exist_ok=args.reuse_topaz)
    raw = args.catalog.read_bytes(); parent_sha = hashlib.sha256(raw).hexdigest().upper()
    cat = registry.read_sealed_catalog_index(args.catalog, parent_sha)
    owners = {('0x%04X' % a['animation_id'] if isinstance(a['animation_id'], int) else a['animation_id']): a['owner']
              for a in cat['animations']}
    palettes = Palettes(); shards = [dict(s) for s in cat['shards']]
    seen, rows, oracle, per_animation = set(), [], [], []
    report_path = out / 'report.json'
    for animation in animations:
        owner = owners.get(animation)
        if owner is None: raise SystemExit(f'{animation} not in catalog')
        if owner in EXCLUDED_OWNERS: raise SystemExit(f'{animation}: owner {owner} excluded, {EXCLUDED_OWNERS[owner]}')
        t0 = time.perf_counter()
        resources = load_resources(cat, args.shards, animation, palettes, seen)
        tables, stats, topaz = interpolate_animation(resources, owner, out / 'work' / animation, args.reuse_topaz)
        for r in resources:
            native = r['leaf']['cycles']; nc = len(native)
            annex = [tables.get((r['ref'], c), [NONE] * len(cy)) for c, cy in enumerate(native)]
            st = stats.get(r['ref'], dict(intermediates=0, empty=0, kept=0, total=0))
            shard = shards[r['route']['shard_index']]; old_bytes = shard['registry_bytes']
            if st['intermediates']:
                cycles = [list(map(int, c)) for c in native] + annex + [[NONE, MARKER, nc]]
                with tempfile.TemporaryDirectory() as tmp:
                    leaf = Path(tmp) / 'leaf.registry'
                    info = leaves.write(leaf, [dict(resref=r['ref'], source_sha256=r['leaf']['source_sha256'],
                                                    frames=r['frames'], cycles=cycles)], r['profile'])
                    v10 = compact.compact(leaf.read_bytes())
                sha, crc, size = file_info(v10)
                (out / 'shards' / registry.catalog_shard_filename(sha)).write_bytes(v10)
                shard.update(sha256=sha, crc32=crc, frame_count=info['frame_count'], index_bytes=info['index_bytes'],
                             registry_bytes=size, registry='iee-assets/creature-sprites/' + registry.catalog_shard_filename(sha))
            rows.append(dict(animation=animation, owner=owner, resref=r['ref'], kind=int(r['profile'].kind),
                             fraction=r['fraction'], loop=r['loop'], native_frames=len(r['leaf']['frames']),
                             frames=len(r['frames']), intermediates=st['intermediates'], empty_dropped=st['empty'],
                             kept_pixel_ratio=round(st['kept'] / max(st['total'], 1), 5),
                             sha256=shard['sha256'], bytes=shard['registry_bytes'], original_bytes=old_bytes,
                             rebuilt=bool(st['intermediates'])))
            for c, cy in enumerate(native):
                for k, value in enumerate(cy):
                    inter = annex[c][k]
                    oracle.append(f"{animation[2:]} {r['ref']} {c} {k} {value} {inter if inter != NONE else -1}")
        per_animation.append(dict(animation=animation, owner=owner, resources=len(resources), topaz=topaz,
                                  intermediates=sum(s['intermediates'] for s in stats.values()),
                                  seconds=round(time.perf_counter() - t0, 1)))
        report_path.write_text(json.dumps(dict(status='running', animations=per_animation), indent=1) + '\n', encoding='utf-8')
        print(json.dumps(per_animation[-1]), flush=True)
    components = [dict(c) for c in cat['components']]
    for comp in components:
        part = shards[comp['shard_start']:comp['shard_start'] + comp['shard_count']]
        comp['digest'] = registry.catalog_component_digest(cat['scale'], [registry.catalog_shard_entry_bytes(s, None) for s in part])
        for key in ('frame_count', 'index_bytes', 'registry_bytes'):
            comp[key] = sum(int(s[key]) for s in part)
    result = registry.write_registry_catalog_index(out / 'CreatureSprites-XN.catalog', cat['scale'], cat['animations'],
                                                   components, shards, cat['directory'],
                                                   [c['digest'] for c in components], {})
    (out / 'probe-oracle.txt').write_text('\n'.join(oracle) + '\n', encoding='ascii')
    report = dict(status='done', parent_catalog=str(args.catalog), parent_catalog_sha256=parent_sha,
                  catalog_sha256=result['sha256'], topaz_filter=TVAI_FILTER, animations=per_animation, resources=rows,
                  totals=dict(intermediates=sum(x['intermediates'] for x in rows),
                              empty_dropped=sum(x['empty_dropped'] for x in rows),
                              rebuilt_shards=sum(x['rebuilt'] for x in rows),
                              bytes=sum(x['bytes'] for x in rows), original_bytes=sum(x['original_bytes'] for x in rows)),
                  wall_s=round(time.perf_counter() - t_all, 1))
    report_path.write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')
    print(json.dumps(report['totals'] | dict(catalog=result['sha256'][:16], wall_s=report['wall_s'])))


if __name__ == '__main__':
    main()
