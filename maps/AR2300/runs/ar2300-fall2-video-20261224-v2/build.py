"""AR2300: MiniMax clip 00041 as FALL2 (right cascade ramp); FALLA1 and FALLA2 are hidden.

ComfyUI python (cv2). Same recipe as ar2300-fall1-video-20261224-v2, whose helpers are imported.
The clip loops from frame 4 to 55 (0-3 are frozen). It is resampled at constant water speed to
36 frames over 9 native slots at 15 fps, so that the ramp flows as fast as FALL1A.
"""
import hashlib, json, struct, subprocess, sys
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

RUN = Path(__file__).resolve().parent
ROOT = RUN.parents[3]
LEFT = ROOT / 'maps/AR2300/runs/ar2300-fall1-video-20261224-v2'
CLIP = ROOT / 'maps/AR2300/animations/FALL2/sources/MiniMax_H3_00041_/MiniMax_H3_00041_.mp4'
OUT = ROOT / 'build' / RUN.name
sys.argv[1:] = [str(CLIP)]
text = (LEFT / 'build.py').read_text(encoding='utf-8')
fall1 = {'__file__': str(LEFT / 'build.py'), '__name__': 'fall1'}
exec(compile(text[:text.rindex('\nmain()')], 'fall1', 'exec'), fall1)
must, sha, step, bam, register = (fall1[k] for k in ('must', 'sha', 'step', 'bam', 'register'))
fall1.update(TX0=17, TY0=1, TX1=30, TY1=14)

ZONE = fall1['GAME'] / 'iee-assets/areas/AR2300'
FIRST, FRAMES, SLOTS = 4, 36, 9           # 36 / (9/15 s) = 60 fps
X0, Y0 = 17 * 64, 64
POS, BOX = (1550, 512), (640, 350, 1130, 890)
LIP = ((757, 597), (861, 453))            # crest, x2 pixels from the origin above
FADE, BLUR = (-120, 30), (-120, 60, 4.0)
LIFT = 1.09                               # v1 in game: ramp luma 82, own pool 86, left ramp 89.5
BASE = ((926, 860), (1086, 707))          # ledge that hides the foot of the ramp
SHADE = (55, .70)
POOL, LUMA_KEEP = np.array(fall1['POOL']), fall1['LUMA_KEEP']
RAMP = [(740, 560), (960, 560), (1080, 690), (930, 840)]
LEFT_SPEED = 6.35 * 405 / 17              # FALL1A, x2 pixels per second, phase correlation


def shift(a, b, mask, P=96):
    """Sub-pixel displacement of the water between two high-passed frames."""
    han, acc = np.outer(np.hanning(P), np.hanning(P)), 0
    for y in range(540, 864 - P, 24):
        for x in range(700, 1100 - P, 24):
            if mask[y:y + P, x:x + P].all():
                p, q = a[y:y + P, x:x + P] * han, b[y:y + P, x:x + P] * han
                acc = acc + np.conj(np.fft.rfft2(p)) * np.fft.rfft2(q) / np.sqrt((p * p).sum() * (q * q).sum())
    c = np.fft.fftshift(np.fft.irfft2(acc, s=(P, P)))
    j, i = np.unravel_index(c.argmax(), c.shape)
    peak = lambda l, m, r: (r - l) / (2 * (2 * m - l - r))
    return np.array([i - P // 2 + peak(*c[j, i - 1:i + 2]), j - P // 2 + peak(*c[j - 1:j + 2, i])])


def main():
    plate = fall1['map_plate']()
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(CLIP), '-an', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                         check=True, capture_output=True).stdout
    v = np.frombuffer(raw, np.uint8).reshape(-1, 1280, 1280, 3)
    must(len(v) == 56, 'unexpected clip')
    # fewer solid details than on the left: same estimator, lower inlier floor
    src = text[text.index('def register'):text.index('def unpack_installed')].replace('ok.sum() > 400', 'ok.sum() > 150')
    exec(src, fall1)
    A, inliers, err = fall1['register'](v, plate)
    H, W = plate.shape[0] // 2, plate.shape[1] // 2
    M = A * .5; M[:, 2] -= .25
    water = 255 - cv2.resize(plate[..., 3], (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    (ax, ay), (bx, by) = LIP
    dist = ((yy - ay) * (bx - ax) - (xx - ax) * (by - ay)) / np.hypot(bx - ax, by - ay)

    # constant-speed clock
    ramp = np.zeros((H, W), np.uint8); cv2.fillPoly(ramp, [np.int32(RAMP)], 1)
    img = [cv2.warpAffine(f, M, (W, H), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE) for f in v]
    high = [cv2.GaussianBlur(g, (0, 0), 1) - cv2.GaussianBlur(g, (0, 0), 7)
            for g in (cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32) for f in img)]
    ids = list(range(FIRST, 56)); n = len(ids)
    moves = np.array([shift(high[ids[i]], high[ids[(i + 1) % n]], ramp) for i in range(n)])
    flow = moves.sum(0); travel = float(np.hypot(*flow)); unit = flow / travel
    at = np.concatenate([[0], np.cumsum(moves @ unit)])
    speed = travel / (SLOTS / 15)
    print('travel', round(travel, 1), 'x2 px, speed', round(speed, 1), 'left', round(LEFT_SPEED, 1), 'wrap', moves[-1].round(2))
    must(abs(speed / LEFT_SPEED - 1) < .08, 'speed differs from the left cascade')

    alpha = np.zeros((H, W), np.float32); l, t, r, b = BOX
    alpha[t:b, l:r] = water[t:b, l:r] / 255
    # the pool goes on past both ends of the crest: fade out before the clip border
    alpha *= step(dist, *FADE) * step(yy, 372, 450) * step(xx, 648, 725)
    _, lab, st, _ = cv2.connectedComponentsWithStats((alpha > .004).astype(np.uint8))
    alpha[lab != lab[700, 940]] = 0
    ys, xs = np.where(alpha > .002)
    l, t = int(xs.min() - 2) // 2 * 2, int(ys.min() - 2) // 2 * 2
    r, b = int(xs.max() + 4) // 2 * 2, int(ys.max() + 4) // 2 * 2
    # water colour under the contour, from water at least 3 px inside
    core = cv2.erode((water > 250).astype(np.uint8), np.ones((7, 7)))
    idx = cv2.distanceTransformWithLabels(1 - core, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)[1]
    ky, kx = np.where(core); lut = np.zeros(idx.max() + 1, np.int64); lut[idx[ky, kx]] = ky * W + kx
    near = lut[idx]

    # colour: clip pool -> in-game pool; ramp keeps LUMA_KEEP of its brightness difference, pool hue
    lum = lambda c: float(np.dot(c, (.2126, .7152, .0722)))
    mean = np.mean([f.astype(np.float32) for f in img[4::8]], 0)
    crest = (core > 0) & (dist < -30) & (dist > -130) & (xx > 640) & (yy > 380)
    clip_pool, clip_ramp = mean[crest].mean(0), mean[ramp > 0].mean(0)
    k = step(dist, -20, 130)[..., None]
    excess = (1 + (lum(clip_ramp) / lum(clip_pool) - 1) * LUMA_KEEP) * LIFT
    gain = (POOL / clip_pool) * (1 - k) + (POOL / clip_ramp * excess) * k
    (cx, cy), (dx, dy) = BASE
    up = -((yy - cy) * (dx - cx) - (xx - cx) * (dy - cy)) / np.hypot(dx - cx, dy - cy)
    gain = (gain * (SHADE[1] + (1 - SHADE[1]) * step(up, 0, SHADE[0]))[..., None]).astype(np.float32)
    soft = (1 - step(dist, BLUR[0], BLUR[1]))[..., None]
    print('clip pool', clip_pool.round(1), 'ramp', clip_ramp.round(1), 'excess', round(excess, 3))

    frames, used = [], []
    for i in range(FRAMES):
        s = i * travel / FRAMES
        j = int(np.abs(at[:n] - s).argmin()); d = (s - at[j]) * unit
        used.append([ids[j], round(float(s - at[j]), 2)])
        f = cv2.warpAffine(v[ids[j]], M + np.array([[0, 0, d[0]], [0, 0, d[1]]]), (W, H), flags=cv2.INTER_LANCZOS4,
                           borderMode=cv2.BORDER_REPLICATE)
        c = f.reshape(-1, 3)[near].astype(np.float32)
        c = (c * (1 - soft) + cv2.GaussianBlur(c, (0, 0), BLUR[2]) * soft) * gain
        frames.append(np.dstack([c, alpha * 255])[t:b, l:r].round().clip(0, 255).astype(np.uint8))

    # pack: copy the installed one, swap three resources
    reg = (ZONE / 'AreaAnimations-X4.registry').read_bytes()
    man = json.loads((ZONE / 'manifest.json').read_text(encoding='utf-8'))
    cand = OUT / 'pack'; cand.mkdir(parents=True, exist_ok=False); (OUT / 'override').mkdir()
    h2, w2 = frames[0].shape[:2]
    small = [cv2.resize(f, (w2 // 2, h2 // 2), interpolation=cv2.INTER_AREA) for f in frames]
    table = [i * FRAMES // SLOTS for i in range(SLOTS)]
    centre = (POS[0] - (X0 + l // 2), POS[1] - (Y0 + t // 2))
    blank = np.zeros((16, 16, 4), np.uint8)
    # one opaque colour is enough for the palette of a fully transparent BAM
    seed = np.full((8, 8, 4), 255, np.uint8)
    empty = bytearray(bam([seed], (4, 4))); empty[-64:] = bytes(64)
    new = {'FALL2': (frames, table, (60, 1), centre, bam([small[i] for i in table], centre)),
           'FALLA1': ([blank], [0], (15, 1), (4, 4), bytes(empty)),
           'FALLA2': ([blank], [0], (15, 1), (4, 4), bytes(empty))}
    records, off, total = bytearray(), 24, 0
    for res in man['resources']:
        start = off
        name, count, cycles = struct.unpack_from('<8sII', reg, off)
        name = name.rstrip(b'\0').decode(); off += 56 + 8 * count
        for _ in range(2 * cycles):
            off += 4 + 4 * struct.unpack_from('<I', reg, off)[0]
        must(name == res['resref'] and count == res['frame_count'], 'registry/manifest order')
        if name not in new:
            records += reg[start:off]
            for fr in res['frames']:
                data = (ZONE / fr['asset']).read_bytes(); must(sha(data) == fr['sha256'], fr['asset'])
                (cand / fr['asset']).write_bytes(data); total += len(data)
            continue
        fs, slots, (tn, td), ctr, native = new[name]
        h, w = fs[0].shape[:2]; m = len(fs)
        records += struct.pack('<8s2I5I4II', name.encode(), m, 1, 1, 15, 1, tn, td, 0, 0, 0, 0, 2)
        records += struct.pack('<2I', w // 2, h // 2) * m
        records += struct.pack(f'<I{len(slots)}I', len(slots), *slots) + struct.pack(f'<I{m}I', m, *range(m))
        meta = []
        for i, f in enumerate(fs):
            data, asset = f.tobytes(), f'AAX4-{name}-frame{i:03d}.rgba'
            (cand / asset).write_bytes(data); total += len(data)
            meta.append(dict(frame=i, logical_size_x1=[w // 2, h // 2], centre_x1=list(ctr), asset=asset,
                             sha256=sha(data), bytes=len(data), physical_size_x2=[w, h]))
        (OUT / 'override' / f'{name}.BAM').write_bytes(native)
        res.clear(); res.update(resref=name, frame_count=m, cycle_count=1, geometry_mode='uniform',
            cycles=[dict(cycle=0, native_frame_indices=slots, timeline_frame_indices=list(range(m)))],
            playback_mode='TimedTimeline', native_fps=dict(numerator=15, denominator=1),
            target_fps=dict(numerator=tn, denominator=td), frames=meta)
    must(off == len(reg), 'trailing data'); must(total < 512 << 20, 'pack over 512 MiB')
    out = reg[:24] + bytes(records)
    man.update(registry_sha256=sha(out), registry_bytes=len(out), raw_bytes=total,
               frame_count=sum(x['frame_count'] for x in man['resources']))
    man['provenance']['dev_custom_cascade_right'] = RUN.relative_to(ROOT).as_posix()
    (cand / 'AreaAnimations-X4.registry').write_bytes(out)
    (cand / 'manifest.json').write_text(json.dumps(man, indent=2) + '\n', encoding='utf-8')

    # preview over the clip pool graded to the in-game one
    top = cv2.resize(plate[..., :3], (W, H), interpolation=cv2.INTER_AREA); solid = 1 - water[..., None] / 255
    under = np.broadcast_to(cv2.GaussianBlur(mean, (0, 0), 2) * (POOL / clip_pool), top.shape)
    under = np.where((dist[..., None] > 40), POOL * .9, under)
    for i in range(FRAMES):
        im = top * solid + under * (1 - solid)
        f = frames[i].astype(np.float32); a = f[..., 3:] / 255
        im[t:b, l:r] = im[t:b, l:r] * (1 - a) + f[..., :3] * a
        Image.fromarray(im[330:930, 560:1260].round().clip(0, 255).astype(np.uint8)).save(OUT / f'preview{i:02d}.png')
    Image.fromarray((alpha * 255).astype(np.uint8)[330:930, 560:1260]).save(OUT / 'mask.png')
    report = dict(area='AR2300', clip_sha256=sha(CLIP.read_bytes()), hidden=['FALLA1', 'FALLA2'], frames=FRAMES,
                  native_slots=SLOTS, scale=2, loop_seconds=SLOTS / 15, speed_x2_px_per_s=round(speed, 1),
                  left_speed_x2_px_per_s=round(LEFT_SPEED, 1), source_frame_and_shift=used,
                  affine_video_to_x4=A.tolist(), inliers=inliers, median_error_x4_px=err,
                  geometry=dict(world_x1=[X0 + l // 2, Y0 + t // 2, w2 // 2, h2 // 2], centre=list(centre)),
                  raw_bytes=total, old_registry_sha256=sha(reg), registry_sha256=sha(out),
                  bams={p.name: sha(p.read_bytes()) for p in sorted((OUT / 'override').iterdir())})
    (RUN / 'build.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({x: report[x] for x in report if x != 'source_frame_and_shift'}, indent=1)); print(used)


main()
