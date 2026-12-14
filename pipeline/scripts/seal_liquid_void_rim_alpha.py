"""Seal the transparent x4 rim of liquid-cell base tiles that face a void (sentinel) cell.

Symptom (AR0603, 2026-12-14): thin bright line along the staircase of oil cells next to the black
void. The flagged cell's primary is opaque black, but its outer 4 px x4 (padding + first core px)
are alpha ~0, so the liquid overlay drawn under the whole cell shows through.

Fix: on each side of a flagged cell whose neighbour is a sentinel/void cell, every 4x4 BC3 block of
the padding column and the first core column becomes alpha 255 when all its pixels are black
(lum <= --max-lum) and the next block inward is opaque (min alpha >= --min-inner-alpha).
Only BC3 alpha bytes of those blocks change; RGB and every other byte are kept.
Read-only without --run; writes changed PVRZ + report to a new --output directory.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_water_route1_batch import parse_wed, parse_standalone_tis, parse_pvr  # noqa: E402
from mos_decode import decode_pvrz_page  # noqa: E402

SENTINEL = 0xFFFFFFFF
OPAQUE_ALPHA_BLOCK = bytes([255, 255, 0, 0, 0, 0, 0, 0])


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--override', type=Path, required=True)
    ap.add_argument('--wed', required=True)
    ap.add_argument('--slot-bits', type=int, default=2, help='WED overlay flag bits of the liquid (default slot 1)')
    ap.add_argument('--max-lum', type=float, default=2.0)
    ap.add_argument('--min-inner-alpha', type=int, default=240)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--run', action='store_true')
    a = ap.parse_args()
    ov, wed = a.override, a.wed.upper()
    parsed = parse_wed((ov / f'{wed}.WED').read_bytes())
    base = parsed['layers'][0]['tis'].upper()
    tis = parse_standalone_tis((ov / f'{base}.TIS').read_bytes())
    prefix = base[0] + base[2:]
    cells = {(c['x'], c['y']): c for c in parsed['cells']}

    def entry(cell):
        return tis['entries'][cell['primary'][0]] if cell else None

    edits = {}  # page -> set of (block_row, block_col)
    sides = []
    for (x, y), c in cells.items():
        if not c['flags'] & a.slot_bits or c['count'] != 1:
            continue
        pg, tx, ty = entry(c)
        if pg == SENTINEL:
            continue
        assert (tx % 264, ty % 264) == (4, 4), f'{wed} ({x},{y}): unproven 4px padding'
        for side, dx, dy in (('L', -1, 0), ('R', 1, 0), ('T', 0, -1), ('B', 0, 1)):
            n = cells.get((x + dx, y + dy))
            ne = entry(n)
            if ne is not None and ne[0] != SENTINEL:
                continue
            bx0, by0 = (tx - 4) // 4, (ty - 4) // 4   # block origin of padded 264 tile (66x66 blocks)
            if side == 'L':   rim = [(by0 + j, bx0 + k) for j in range(66) for k in (0, 1)]; inner = lambda r, cc, bx0=bx0: (r, bx0 + 2)
            elif side == 'R': rim = [(by0 + j, bx0 + k) for j in range(66) for k in (65, 64)]; inner = lambda r, cc, bx0=bx0: (r, bx0 + 63)
            elif side == 'T': rim = [(by0 + k, bx0 + j) for j in range(66) for k in (0, 1)]; inner = lambda r, cc, by0=by0: (by0 + 2, cc)
            else:             rim = [(by0 + k, bx0 + j) for j in range(66) for k in (65, 64)]; inner = lambda r, cc, by0=by0: (by0 + 63, cc)
            sides.append({'cell': [x, y], 'side': side, 'page': pg, 'rim': rim, 'inner': inner})
            edits.setdefault(pg, [])

    report = {'schema': 'bg2-liquid-void-rim-alpha-v1', 'wed': wed, 'base': base, 'run': a.run,
              'max_lum': a.max_lum, 'min_inner_alpha': a.min_inner_alpha, 'sides': [], 'pages': []}
    if a.run:
        a.output.mkdir(parents=True, exist_ok=False)
    for pg in sorted(edits):
        name = f'{prefix}{pg:02d}'.upper() + '.PVRZ'
        packed = (ov / name).read_bytes()
        raw, fmt, width, height, offset = parse_pvr(packed)
        assert fmt == 11, f'{name}: BC3 required'
        img = np.asarray(decode_pvrz_page(packed).convert('RGBA')).astype(np.int32)
        blocks = np.frombuffer(raw, np.uint8, offset=offset).reshape(height // 4, width // 4, 16)
        before = blocks.copy()
        changed = 0
        for s in [s for s in sides if s['page'] == pg]:
            n_side = 0
            for (r, cc) in s['rim']:
                px = img[r * 4:r * 4 + 4, cc * 4:cc * 4 + 4]
                ir, ic = s['inner'](r, cc)
                inner_px = img[ir * 4:ir * 4 + 4, ic * 4:ic * 4 + 4]
                if px[..., 3].min() >= 250:
                    continue
                if px[..., :3].mean(-1).max() > a.max_lum or inner_px[..., 3].min() < a.min_inner_alpha:
                    continue
                blocks[r, cc, :8] = np.frombuffer(OPAQUE_ALPHA_BLOCK, np.uint8)
                n_side += 1
            report['sides'].append({'cell': s['cell'], 'side': s['side'], 'page': name, 'blocks_sealed': n_side})
            changed += n_side
        assert np.array_equal(before[..., 8:], blocks[..., 8:]), 'RGB changed'
        result = packed
        if changed:
            result = struct.pack('<I', len(raw)) + zlib.compress(bytes(raw), 9)
            assert zlib.decompress(result[4:]) == bytes(raw)
            if a.run:
                (a.output / name).write_bytes(result)
        report['pages'].append({'name': name, 'blocks_sealed': changed, 'source_sha256': sha(packed),
                                'output_sha256': sha(result) if changed else None})
    report['summary'] = {'void_sides': len(sides), 'pages_changed': sum(p['blocks_sealed'] > 0 for p in report['pages']),
                         'blocks_sealed': sum(p['blocks_sealed'] for p in report['pages'])}
    print(json.dumps(report['summary']))
    if a.run:
        (a.output / 'report.json').write_text(json.dumps(report, indent=1) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
