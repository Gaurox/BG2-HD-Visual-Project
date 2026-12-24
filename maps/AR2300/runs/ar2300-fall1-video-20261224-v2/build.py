"""AR2300: MiniMax cascade video as area animations FALL1A (upper) and FALL1B (lower).

ComfyUI python (cv2). 54 unique frames over 34 native BAM slots at 15 fps (2.267 s).
"""
import copy, hashlib, json, struct, subprocess, sys
from pathlib import Path
from zlib import crc32
import cv2
import numpy as np
from PIL import Image

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
sys.path.insert(0, str(ROOT / 'pipeline/scripts'))
from mos_decode import decode_pvrz_page
from workspace_paths import get_path

GAME = get_path('bg2ee_game_root', required=True)
# pack before any prototype: kept by whichever version is installed
BASE = next(p for p in (GAME / f'iee-assets/before-ar2300-fall1-video-20261224-v{n}' for n in (1, 2)) if p.is_dir())
OVR = GAME / 'override'
CLIP = Path(sys.argv[1])
OUT = ROOT / 'build' / RUN.name
FRAMES, SLOTS = 54, 34            # source frames 55-56 repeat frame 1
RATE = (15, 1, 405, 17)           # 54 / (34/15) = 405/17 fps
TX0, TY0, TX1, TY1 = 8, 3, 20, 16 # WED tiles around the cascade
X0, Y0 = TX0 * 64, TY0 * 64       # world x1 origin
# Coordinates below: x2 pixels from that origin. Lip = crest where the pool tips over.
LIP = ((904, 234), (1160, 346))
FADE = (-120, 30)                 # signed distance to the lip: alpha 0 -> 1
POOL = (71.5, 82.3, 86.0)         # in-game pool above the crest, user capture 2026-12-24
FALL = (84.5, 102.5, 112.5)       # in-game v1 cascade, same capture
LUMA_KEEP = .60                   # share of the v1 brightness excess kept away from the crest
BASES = {'FALL1A': ((783, 543), (1015, 652)), 'FALL1B': ((235, 1512), (272, 1530))}
SHADE = (55, .70)                 # contact shadow above the floor: length, gain at the edge
BLUR = (-120, 60, 4.0)             # blur 1 -> 0, sigma
PARTS = {'FALL1A': ((991, 526), (770, 100, 1185, 662)),
         'FALL1B': ((764, 779), (225, 812, 822, 1536))}


def must(ok, text):
    if not ok:
        raise ValueError(text)


sha = lambda b: hashlib.sha256(b).hexdigest()
step = lambda v, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((v - a) / (b - a), 0, 1))


def map_plate():
    t, w = (OVR / 'AR2300.TIS').read_bytes(), (OVR / 'AR2300.WED').read_bytes()
    must(struct.unpack_from('<I', t, 12)[0] == 12 and struct.unpack_from('<I', t, 20)[0] == 256, 'TIS is not x4')
    width, _, _, _, _, tm, lk = struct.unpack_from('<HH8sHHII', w, struct.unpack_from('<I', w, 16)[0])
    pages, plate = {}, Image.new('RGBA', ((TX1 - TX0) * 256, (TY1 - TY0) * 256))
    for ty in range(TY0, TY1):
        for tx in range(TX0, TX1):
            i = struct.unpack_from('<H', w, lk + 2 * struct.unpack_from('<H', w, tm + 10 * (ty * width + tx))[0])[0]
            pg, x, y = struct.unpack_from('<3I', t, 24 + 12 * i)
            if pg not in pages:
                pages[pg] = decode_pvrz_page((OVR / f'A2300{pg:02d}.PVRZ').read_bytes()).convert('RGBA')
            plate.paste(pages[pg].crop((x, y, x + 256, y + 256)), ((tx - TX0) * 256, (ty - TY0) * 256))
    return np.asarray(plate)


def video():
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(CLIP), '-an', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         check=True, capture_output=True).stdout
    v = np.frombuffer(raw, np.uint8).reshape(-1, 1440, 1440, 3)
    must(len(v) == 56, 'unexpected clip')
    return v[:FRAMES]


def register(v, plate):
    sift, clahe = cv2.SIFT_create(20000), cv2.createCLAHE(3, (16, 16))
    solid = cv2.erode((plate[..., 3] > 250).astype(np.uint8) * 255, np.ones((25, 25)))
    km, dm = sift.detectAndCompute(clahe.apply(cv2.cvtColor(plate[..., :3], cv2.COLOR_RGB2GRAY)), solid)
    p, r = [], []
    for f in (0, 18, 36, 53):
        kv, dv = sift.detectAndCompute(clahe.apply(cv2.cvtColor(v[f], cv2.COLOR_RGB2GRAY)), None)
        for a, b in cv2.BFMatcher().knnMatch(dv, dm, k=2):
            if a.distance < .75 * b.distance:
                p.append(kv[a.queryIdx].pt); r.append(km[a.trainIdx].pt)
    p, r = np.float32(p), np.float32(r)
    A, ok = cv2.estimateAffine2D(p, r, ransacReprojThreshold=2, maxIters=20000, confidence=.9999)
    ok = ok.ravel() > 0
    err = np.linalg.norm(p[ok] @ A[:, :2].T + A[:, 2] - r[ok], axis=1)
    must(ok.sum() > 400 and np.median(err) < 1.2, 'registration too weak')
    return A, int(ok.sum()), float(np.median(err))


def unpack_installed():
    d = (BASE / 'AR2300.grouped').read_bytes()
    reg = (BASE / 'AR2300/AreaAnimations-X4.registry').read_bytes()
    magic, size, rcrc, n = struct.unpack_from('<8sQII', d)
    must(magic == b'AAX4GRP1' and size == len(d) and rcrc == crc32(reg), 'grouped pack does not match registry')
    for i in range(n):
        W, H, x, y, w, h, po, mo, packed, pc, mc, edge = struct.unpack_from('<6IQQ4I', d, 24 + 56 * i)
        px = np.frombuffer(d, np.uint8, packed, po).reshape(-1, 4)
        must(crc32(px.tobytes()) == pc, 'grouped CRC')
        out = np.zeros((H, W, 4), np.uint8)
        if w:
            on = np.ones((h, w), bool)
            if edge:
                cols, rows = -(-w // edge), -(-h // edge)
                bits = np.unpackbits(np.frombuffer(d, np.uint8, (cols * rows + 7) // 8, mo), bitorder='little')
                on = np.kron(bits[:cols * rows].reshape(rows, cols), np.ones((edge, edge), np.uint8))[:h, :w] > 0
            out[y:y + h, x:x + w][on] = px
        yield out


def bam(frames, centre):
    """Uncompressed BAM V1, one cycle; also the native fallback if the HD pack is off."""
    h, w = frames[0].shape[:2]
    strip = np.concatenate([f[..., :3][f[..., 3] > 127] for f in frames[::6]])
    pal = Image.fromarray(strip[None]).quantize(255, method=Image.Quantize.MEDIANCUT)
    table = (pal.getpalette() + [0] * 768)[:765]
    ref = Image.new('P', (1, 1)); ref.putpalette(table + table[:3])
    n = len(frames)
    fo = 24; co = fo + 12 * n; po = co + 4; lo = po + 1024; do = lo + 2 * n
    out = bytearray(struct.pack('<8sHBBIII', b'BAM V1  ', n, 1, 0, fo, po, lo))
    for i in range(n):
        out += struct.pack('<HHhhI', w, h, *centre, (do + i * w * h) | 0x80000000)
    out += struct.pack('<HH', n, 0) + bytes((0, 255, 0, 0))
    for i in range(255):
        out += bytes((table[3 * i + 2], table[3 * i + 1], table[3 * i], 0))
    out += struct.pack(f'<{n}H', *range(n))
    for f in frames:
        q = np.asarray(Image.fromarray(f[..., :3]).quantize(palette=ref, dither=0)).astype(np.int32)
        out += np.where(f[..., 3] > 127, np.minimum(q, 254) + 1, 0).astype(np.uint8).tobytes()
    return bytes(out)


def main():
    plate, v = map_plate(), video()
    A, inliers, err = register(v, plate)
    print('affine', A.round(5).tolist(), inliers, round(err, 3))
    H, W = plate.shape[0] // 2, plate.shape[1] // 2
    # x4 -> x2 pixel centres
    M = A * .5; M[:, 2] -= .25
    water = 255 - cv2.resize(plate[..., 3], (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    (ax, ay), (bx, by) = LIP
    dist = ((yy - ay) * (bx - ax) - (xx - ax) * (by - ay)) / np.hypot(bx - ax, by - ay)
    regions = {}
    for name, (_, (l, t, r, b)) in PARTS.items():
        alpha = np.zeros((H, W), np.float32)
        alpha[t:b, l:r] = water[t:b, l:r] / 255
        if name == 'FALL1A':
            alpha *= step(dist, *FADE) * step(yy, 186, 226)  # the clip starts at y=184
        n, lab, st, _ = cv2.connectedComponentsWithStats((alpha > .004).astype(np.uint8))
        alpha[lab != 1 + st[1:, 4].argmax()] = 0
        ys, xs = np.where(alpha > .002)
        l, t = (xs.min() - 2) // 2 * 2, (ys.min() - 2) // 2 * 2
        r, b = (xs.max() + 4) // 2 * 2, (ys.max() + 4) // 2 * 2
        # colour under the contour comes from water at least 2 px inside
        core = cv2.erode((water > 250).astype(np.uint8), np.ones((5, 5)))
        idx = cv2.distanceTransformWithLabels(1 - core, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)[1]
        ky, kx = np.where(core); lut = np.zeros(idx.max() + 1, np.int64); lut[idx[ky, kx]] = ky * W + kx
        regions[name] = (alpha, (l, t, r, b), lut[idx])
    soft = (1 - step(dist, BLUR[0], BLUR[1]))[..., None]
    lum = lambda c: float(np.dot(c, (.2126, .7152, .0722)))
    pool, fall = np.array(POOL), np.array(FALL)
    low = lum(pool) / lum(fall)
    chroma = pool / fall / low            # pool hue and saturation at constant luminance
    level = low + (1 - low) * LUMA_KEEP * step(dist, -20, 130)
    grade = {}
    for name, ((cx, cy), (dx, dy)) in BASES.items():
        up = -((yy - cy) * (dx - cx) - (xx - cx) * (dy - cy)) / np.hypot(dx - cx, dy - cy)
        shade = SHADE[1] + (1 - SHADE[1]) * step(up, 0, SHADE[0])
        lv = level if name == 'FALL1A' else low + (1 - low) * LUMA_KEEP
        grade[name] = (lv * shade)[..., None] * chroma.astype(np.float32)
    hd = {k: [] for k in PARTS}
    for f in v:
        img = cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)
        for name, (alpha, (l, t, r, b), near) in regions.items():
            c = img.reshape(-1, 3)[near].astype(np.float32)
            if name == 'FALL1A':
                c = c * (1 - soft) + cv2.GaussianBlur(c, (0, 0), BLUR[2]) * soft
            c = c * grade[name]
            hd[name].append(np.dstack([c, alpha * 255])[t:b, l:r].round().clip(0, 255).astype(np.uint8))

    src = BASE / 'AR2300'
    reg = (src / 'AreaAnimations-X4.registry').read_bytes()
    man = json.loads((src / 'manifest.json').read_text(encoding='utf-8'))
    old = list(unpack_installed())
    must(len(old) == man['frame_count'] == 336, 'frame inventory')
    premult = all((o[..., :3].max(2) <= o[..., 3]).all() for o in old[:200])
    print('installed frames premultiplied:', premult)
    cand = OUT / 'pack'; cand.mkdir(parents=True, exist_ok=False)
    (OUT / 'override').mkdir()
    records, off, k, table = bytearray(), 24, 0, [round(i * FRAMES / SLOTS) for i in range(SLOTS)]
    raw_total, geometry = 0, {}
    for res in man['resources']:
        start = off
        name, n, cycles = struct.unpack_from('<8sII', reg, off)
        name = name.rstrip(b'\0').decode(); off += 56 + 8 * n
        for _ in range(2 * cycles):
            off += 4 + 4 * struct.unpack_from('<I', reg, off)[0]
        must(name == res['resref'] and n == res['frame_count'], 'registry/manifest order')
        if name not in PARTS:
            records += reg[start:off]
            for fr in res['frames']:
                data = old[k].tobytes(); k += 1
                must(sha(data) == fr['sha256'], 'installed frame differs: ' + fr['asset'])
                (cand / fr['asset']).write_bytes(data); raw_total += len(data)
            continue
        k += n
        frames = hd[name]
        if premult:
            for f in frames:
                f[..., :3] = (f[..., :3].astype(np.uint16) * f[..., 3:] + 127) // 255
        (px, py), _ = PARTS[name]; l, t = regions[name][1][:2]
        h2, w2 = frames[0].shape[:2]; w1, h1 = w2 // 2, h2 // 2
        centre = (px - (X0 + int(l) // 2), py - (Y0 + int(t) // 2))
        geometry[name] = dict(world_x1=[X0 + int(l) // 2, Y0 + int(t) // 2, w1, h1], centre=list(centre))
        records += struct.pack('<8s2I5I4II', name.encode(), FRAMES, 1, 1, *RATE, 0, 0, 0, 0, 2)
        records += struct.pack('<2I', w1, h1) * FRAMES
        records += struct.pack(f'<I{SLOTS}I', SLOTS, *table) + struct.pack(f'<I{FRAMES}I', FRAMES, *range(FRAMES))
        meta = []
        for i, f in enumerate(frames):
            data = f.tobytes(); asset = f'AAX4-{name}-frame{i:03d}.rgba'
            (cand / asset).write_bytes(data); raw_total += len(data)
            meta.append(dict(frame=i, logical_size_x1=[w1, h1], centre_x1=list(centre), asset=asset,
                             sha256=sha(data), bytes=len(data), physical_size_x2=[w2, h2]))
        small = []
        for i in table:
            f = frames[i].astype(np.float32)
            s = cv2.resize(f, (w1, h1), interpolation=cv2.INTER_AREA)
            if premult:
                s[..., :3] = s[..., :3] * 255 / np.maximum(s[..., 3:], 1)
            small.append(s.round().clip(0, 255).astype(np.uint8))
        (OUT / 'override' / f'{name}.BAM').write_bytes(bam(small, centre))
        res.clear(); res.update(resref=name, frame_count=FRAMES, cycle_count=1, geometry_mode='uniform',
            cycles=[dict(cycle=0, native_frame_indices=table, timeline_frame_indices=list(range(FRAMES)))],
            playback_mode='TimedTimeline', native_fps=dict(numerator=15, denominator=1),
            target_fps=dict(numerator=405, denominator=17), frames=meta)
    must(off == len(reg) and k == len(old), 'trailing data')
    new = reg[:24] + bytes(records)
    must(raw_total < 512 << 20, 'pack over 512 MiB')
    count = sum(r['frame_count'] for r in man['resources'])
    man.update(registry_sha256=sha(new), registry_bytes=len(new), frame_count=count, raw_bytes=raw_total)
    man['provenance']['dev_custom_cascade'] = RUN.relative_to(ROOT).as_posix()
    (cand / 'AreaAnimations-X4.registry').write_bytes(new)
    (cand / 'manifest.json').write_text(json.dumps(man, indent=2) + '\n', encoding='utf-8')

    # previews: median clip stands in for the engine-drawn pool
    under = np.median(np.stack([cv2.warpAffine(f, M, (W, H)) for f in v[::6]]), 0)
    solid = 1 - water[..., None] / 255
    top = cv2.resize(plate[..., :3], (W, H), interpolation=cv2.INTER_AREA)
    for i in (0, 27):
        im = top * solid + under * (1 - solid)
        for name, (_, (l, t, r, b), _) in regions.items():
            f = hd[name][i].astype(np.float32); a = f[..., 3:] / 255
            im[t:b, l:r] = im[t:b, l:r] * (1 - a) + f[..., :3] * (1 if premult else a)
        Image.fromarray(im.round().clip(0, 255).astype(np.uint8)).save(OUT / f'preview{i:02d}.png')
    Image.fromarray(np.maximum(regions['FALL1A'][0], regions['FALL1B'][0]).__mul__(255).astype(np.uint8)).save(OUT / 'mask.png')
    report = dict(area='AR2300', clip_sha256=sha(CLIP.read_bytes()), frames=FRAMES, native_slots=SLOTS, scale=2,
                  loop_seconds=SLOTS / 15, affine_video_to_x4=A.tolist(), inliers=inliers, median_error_x4_px=err,
                  premultiplied=premult, geometry=geometry, raw_bytes=raw_total, old_registry_sha256=sha(reg),
                  registry_sha256=sha(new), bams={p.name: sha(p.read_bytes()) for p in (OUT / 'override').iterdir()})
    (RUN / 'build.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(report, indent=1))


main()
