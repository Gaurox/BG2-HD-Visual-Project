"""GUIBG game files (6 atlas pages: native DXT5 PVRZ + x2 and x4 DXT5) from the x4 picture; same layout and MOS as the previous GUIBG."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import io, json, struct, zlib
import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).parent
PREVIOUS = HERE.parent / 'background-imagegen-20261127-v1/runtime'
OUT = HERE / 'runtime'


def fnv(data):
    value = 14695981039346656037
    for byte in data:
        value = (value ^ byte) * 1099511628211 & 0xFFFFFFFFFFFFFFFF
    return f'{value:016X}'


def dxt(pixels):
    buffer = io.BytesIO()
    Image.fromarray(pixels).save(buffer, format='DDS', pixel_format='DXT5')
    return buffer.getvalue()[128:]


def page(job):
    number, base, medium, high = job
    source, output = dxt(base), np.frombuffer(dxt(high), np.uint8).copy().reshape(1024, 1024, 16)
    output[..., :2] = base[..., 3:]                  # exact alpha: one native pixel = one x4 block
    output[..., 2:8] = 0
    pvr = struct.pack('<13I', 0x03525650, 0, 11, 0, 0, 0, 1024, 1024, 1, 1, 1, 1, 0) + source
    (OUT / f'override/MOS{number}.PVRZ').write_bytes(struct.pack('<I', len(pvr)) + zlib.compress(pvr, 6))
    (OUT / f'iee-assets/UIREVIEW-MOS{number}-x4.dxt5').write_bytes(output.tobytes())
    (OUT / f'iee-assets/UIREVIEW-MOS{number}-x2.dxt5').write_bytes(dxt(medium))
    old = zlib.decompress((PREVIOUS / f'override/MOS{number}.PVRZ').read_bytes()[4:])
    return f'{number} 1024 1024 {fnv(source)}', f'{number} 1024 1024 {fnv(old[52:])}'


def main():
    for folder in ('override', 'iee-assets'):
        (OUT / folder).mkdir(parents=True, exist_ok=True)
    big = cv2.imread(str(HERE / 'seedvr/GUIBG-classic-g1-v2-seedvr7b-x4-8608x6072.png'), cv2.IMREAD_UNCHANGED)
    ys, xs = (np.flatnonzero((big[..., 3] == 0).any(axis)) for axis in (1, 0))
    x0, x1, y0, y1 = xs[0], xs[-1] + 1, ys[0], ys[-1] + 1
    rgb = big[..., :3]                               # prolong the frame under the opening: no dark fringe when filtered
    rgb[y0:y0 + 40, x0:x1], rgb[y1 - 40:y1, x0:x1] = rgb[y0 - 1, x0:x1], rgb[y1, x0:x1]
    rgb[y0:y1, x0:x0 + 40], rgb[y0:y1, x1 - 40:x1] = rgb[y0:y1, x0 - 1:x0], rgb[y0:y1, x1:x1 + 1]
    high = cv2.cvtColor(cv2.resize(rgb, (10200, 7200), interpolation=cv2.INTER_CUBIC), cv2.COLOR_BGR2RGB)
    base = cv2.resize(high, (2550, 1800), interpolation=cv2.INTER_AREA)
    medium = cv2.resize(high, (5100, 3600), interpolation=cv2.INTER_AREA)
    alpha = np.where(cv2.resize(big[..., 3].astype(np.float32), (2550, 1800), interpolation=cv2.INTER_AREA) > 127, 255, 0).astype(np.uint8)
    hole = np.argwhere(alpha == 0)
    print('opening', hole.min(0)[::-1], hole.max(0)[::-1])
    layout = (PREVIOUS / 'override/GUIBG.MOS').read_bytes()
    (OUT / 'override/GUIBG.MOS').write_bytes(layout)
    jobs = []
    for i in range(struct.unpack_from('<I', layout, 16)[0]):
        number, px, py, w, h, x, y = struct.unpack_from('<7I', layout, 24 + 28 * i)
        pages = []
        for scale, picture in ((1, base), (2, medium), (4, high)):
            crop = picture[y * scale:(y + h) * scale, x * scale:(x + w) * scale]
            mask = np.kron(alpha[y:y + h, x:x + w], np.ones((scale, scale), np.uint8))
            crop = np.pad(np.dstack([crop, mask]), ((4 * scale,) * 2, (4 * scale,) * 2, (0, 0)), mode='edge')
            sheet = np.zeros((1024 * scale, 1024 * scale, 4), np.uint8)
            sheet[(py - 4) * scale:(py + h + 4) * scale, (px - 4) * scale:(px + w + 4) * scale] = crop[:, :(1028 - px) * scale]
            sheet[:4 * scale, :4 * scale] = number & 255, number >> 8, 255, 255
            pages.append(sheet)
        jobs.append((number, *pages))
    with ProcessPoolExecutor(3) as pool:
        rows = list(pool.map(page, jobs))
    (HERE / 'registry.json').write_text(json.dumps({'new': [r[0] for r in rows], 'previous': [r[1] for r in rows]}, indent=1))
    print(*rows, sep='\n')


if __name__ == '__main__':
    main()
