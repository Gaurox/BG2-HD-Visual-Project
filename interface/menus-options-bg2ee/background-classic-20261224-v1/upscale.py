"""SeedVR2 7B INT8 / LAB x4 through the running ComfyUI (project workflow), in 3 x 3 overlapping tiles.

The centre tile holds the whole frame, so tile joins only cross leather. python upscale.py <classic|leui> <gamma> [centre]
gamma < 1 brightens the source before SeedVR; the exact inverse is applied afterwards.
"""
from pathlib import Path
import json, sys, time, urllib.request
import cv2
import numpy as np

HERE, API = Path(__file__).parent, 'http://127.0.0.1:8188'
WORKFLOW = HERE.parents[2] / 'pipeline/comfyui/workflows/SeedVR-Image-BG2-Pipeline-7B.api.json'
OVERLAP, SEED = 96, 959948902156062


def post(path, data, kind):
    request = urllib.request.Request(API + path, data, {'Content-Type': kind})
    return json.load(urllib.request.urlopen(request, timeout=60))


def seedvr(tile, name):
    body = b'--b\r\nContent-Disposition: form-data; name="image"; filename="%s"\r\nContent-Type: image/png\r\n\r\n' % name.encode()
    body += cv2.imencode('.png', tile)[1].tobytes() + b'\r\n--b\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n--b--\r\n'
    stored = post('/upload/image', body, 'multipart/form-data; boundary=b')['name']
    graph = json.loads(WORKFLOW.read_text(encoding='utf-8'))
    del graph['65'], graph['66:50']
    graph['1']['inputs']['image'] = stored
    graph['66:57']['inputs'].update({'input': ['1', 0], 'resize_type.multiplier': 4})
    graph['66:54']['inputs']['seed'] = SEED
    graph['9']['inputs']['filename_prefix'] = 'guibg-classic/' + name[:-4]
    job = post('/prompt', json.dumps({'prompt': graph}).encode(), 'application/json')['prompt_id']
    while True:
        history = json.load(urllib.request.urlopen(f'{API}/history/{job}')).get(job)
        if history and history['status']['status_str'] == 'error':
            raise RuntimeError(json.dumps(history['status']['messages'][-1])[:1500])
        if history and history['status']['completed']:
            break
        time.sleep(1)
    image = history['outputs']['9']['images'][0]
    data = urllib.request.urlopen(f"{API}/view?filename={image['filename']}&subfolder={image['subfolder']}&type=output").read()
    return cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)


def cuts(size, first, last):
    """Three spans, multiples of 4, the middle one covering first..last."""
    return [(0, first + OVERLAP), (first, last), (last - OVERLAP, size)]


def main():
    source, gamma, centre = sys.argv[1], float(sys.argv[2]), 'centre' in sys.argv
    if source == 'classic':
        image = cv2.imread(str(HERE / 'GUIBG-classic-2152x1518.png'))
        h, w = image.shape[:2]
        x, y = (w - 1024) // 2, (h - 768) // 2
        ring = cv2.imread(str(HERE / 'source/STON10-repare-1024x768.png'))
        image[y:y + 768, x:x + 1024] = ring          # real picture inside the opening, as context for SeedVR
        box = 484, 296, 1668, 1224
    else:
        image = cv2.imread(str(HERE / 'source/LeUI-BCKGRND-2550x1800.png'))
        h, w = image.shape[:2]
        box = 608, 372, 1944, 1428
    bright = np.round(255 * (image / 255.) ** gamma).astype(np.uint8)
    tag = f'{source}-g{gamma:g}' + ('-v2' if source == 'classic' else '')
    xs, ys = cuts(w, box[0], box[2]), cuts(h, box[1], box[3])
    total, weight = np.zeros((h * 4, w * 4, 3), np.float32), np.zeros((h * 4, w * 4, 1), np.float32)
    for j, (y0, y1) in enumerate(ys):
        for i, (x0, x1) in enumerate(xs):
            if centre and (i, j) != (1, 1):
                continue
            started, path = time.time(), HERE / f'seedvr/tiles/{tag}-{j}{i}.png'
            if path.exists():
                tile = cv2.imread(str(path))
            else:
                tile = seedvr(bright[y0:y1, x0:x1], f'guibg-{tag}-{j}{i}.png')
                cv2.imwrite(str(path), tile)
            print(tag, j, i, tile.shape, f'{time.time() - started:.0f} s', flush=True)
            th, tw = (y1 - y0) * 4, (x1 - x0) * 4
            assert abs(tile.shape[0] - th) < 16 and abs(tile.shape[1] - tw) < 16, (tile.shape, th, tw)
            if tile.shape[:2] != (th, tw):
                tile = cv2.copyMakeBorder(tile, 0, max(0, th - tile.shape[0]), 0, max(0, tw - tile.shape[1]), cv2.BORDER_REPLICATE)[:th, :tw]
            def ramp(n, low, high):
                r, t = np.ones(n, np.float32), np.clip((np.arange(OVERLAP * 4) / 4 - 32) / 32, 1e-4, 1)
                if low: r[:len(t)] = t
                if high: r[-len(t):] = t[::-1]
                return r
            mask = np.outer(ramp(th, j > 0, j < 2), ramp(tw, i > 0, i < 2))[..., None]
            total[y0 * 4:y1 * 4, x0 * 4:x1 * 4] += tile * mask
            weight[y0 * 4:y1 * 4, x0 * 4:x1 * 4] += mask
    if centre:
        return
    result = 255 * (total / weight / 255) ** (1 / gamma)
    alpha = np.full((h * 4, w * 4), 255, np.uint8)
    if source == 'classic':
        alpha[(y + 60) * 4:(y + 708) * 4, (x + 80) * 4:(x + 944) * 4] = 0
    result = np.clip(result + .5, 0, 255).astype(np.uint8)
    result[alpha == 0] = 0
    out = HERE / f'seedvr/GUIBG-{tag}-seedvr7b-x4-{w * 4}x{h * 4}.png'
    cv2.imwrite(str(out), np.dstack([result, alpha]))
    print(out)


if __name__ == '__main__':
    main()
