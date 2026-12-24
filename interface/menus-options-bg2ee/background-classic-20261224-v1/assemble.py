"""Menu background from the classic BG2 frame (STON10*, joins mended by repair_frame.py), at native scale.

The leather around it is quilted from the clean strips between the two classic frames, with minimum-error seams.
Run from the repository root with a Python that has OpenCV: python assemble.py
"""
from pathlib import Path
import cv2
import numpy as np

HERE = Path(__file__).parent
LAYOUT, HOLE = (2550, 1800), (1024, 768)      # menu units of GUIBG
OPENING = (80, 60, 944, 708)                  # inside of the classic outer frame, 864 x 648
SCALE = HOLE[0] / (OPENING[2] - OPENING[0])   # 1.185, applied after the upscale only
PATCH, OVERLAP = 42, 14


def even(leather, tall, wide, colour):
    """Divide out broad light and tint changes, and keep only `colour` of the tint differences between pieces."""
    flat = lambda i: cv2.GaussianBlur(i, (0, 0), sigmaX=wide, sigmaY=tall, borderType=cv2.BORDER_REFLECT)
    grey = cv2.cvtColor(leather, cv2.COLOR_BGR2GRAY)
    tint = leather - grey[..., None]
    tint = tint.mean((0, 1)) + colour * (tint - flat(tint))
    grey = grey / flat(grey) * grey.mean()
    return np.maximum(grey[..., None] + tint, 0)


def strips(ring):
    """Clean leather between the two classic frames, without their soft shadows."""
    boxes = ((92, 80, 164, 690), (862, 80, 936, 690), (130, 72, 340, 116), (450, 72, 570, 116), (690, 72, 890, 116),
             (130, 654, 340, 698), (450, 654, 570, 698), (690, 654, 890, 698))
    result = [even(ring[y0:y1, x0:x1].astype(np.float32), 9, 9, .4) for x0, y0, x1, y1 in boxes]
    target = ring[90:680, 100:156].mean((0, 1))
    return [s * (target / s.mean((0, 1))).astype(np.float32) for s in result]


def seam(error):
    """Mask of the new patch: right of the cheapest top-to-bottom path."""
    cost = error.copy()
    for y in range(1, len(cost)):
        previous = np.pad(cost[y - 1], 1, constant_values=np.inf)
        cost[y] += np.minimum(np.minimum(previous[:-2], previous[1:-1]), previous[2:])
    x, mask = int(cost[-1].argmin()), np.zeros(error.shape, bool)
    for y in range(len(cost) - 1, -1, -1):
        mask[y, x:] = True
        if y:
            low = max(0, x - 1)
            x = low + int(cost[y - 1, low:x + 2].argmin())
    return mask


def quilt(sources, width, height, rng):
    step = PATCH - OVERLAP
    out = np.zeros((height + PATCH, width + PATCH, 3), np.float32)
    used = [np.zeros(s.shape[:2], np.float32) for s in sources]
    for y in range(0, height, step):
        for x in range(0, width, step):
            old, best = out[y:y + PATCH, x:x + PATCH], None
            known = np.zeros((PATCH, PATCH), np.float32)
            known[:, :OVERLAP if x else 0] = 1
            known[:OVERLAP if y else 0] = 1
            for i, source in enumerate(sources):
                if known.any():
                    error = cv2.matchTemplate(source, old, cv2.TM_SQDIFF, mask=np.repeat(known[..., None], 3, 2)) / known.sum()
                else:
                    error = np.zeros((source.shape[0] - PATCH + 1, source.shape[1] - PATCH + 1), np.float32)
                error = error + 40 * used[i][:error.shape[0], :error.shape[1]] + rng.random(error.shape) * 12
                py, px = np.unravel_index(error.argmin(), error.shape)
                if best is None or error[py, px] < best[0]:
                    best = error[py, px], i, py, px
            _, i, py, px = best
            used[i][max(0, py - 12):py + 12, max(0, px - 12):px + 12] += 1
            new = sources[i][py:py + PATCH, px:px + PATCH]
            mask, difference = np.ones((PATCH, PATCH), bool), ((new - old) ** 2).sum(2)
            if x:
                mask[:, :OVERLAP] &= seam(difference[:, :OVERLAP])
            if y:
                mask[:OVERLAP] &= seam(difference[:OVERLAP].T).T
            out[y:y + PATCH, x:x + PATCH] = np.where(mask[..., None], new, old)
    return out[:height, :width]


def main():
    ring = cv2.imread(str(HERE / 'source/STON10-repare-1024x768.png'))
    width, height = (2 * round(n / SCALE / 2) for n in LAYOUT)
    leather = quilt(strips(ring), width, height, np.random.default_rng(10))
    leather = even(leather, 60, 5, 1)                 # vertical streaks
    x, y = (width - 1024) // 2, (height - 768) // 2
    solid = np.zeros((height, width), np.float32)
    solid[y:y + 768, x:x + 1024] = 1
    shadow = cv2.GaussianBlur(solid, (0, 0), 10)
    leather *= 1 - .75 * shadow[..., None]
    image = np.clip(leather + .5, 0, 255).astype(np.uint8)
    image[y:y + 768, x:x + 1024] = ring
    alpha = np.full((height, width), 255, np.uint8)
    left, top, right, bottom = OPENING
    alpha[y + top:y + bottom, x + left:x + right] = 0
    image[alpha == 0] = 0
    cv2.imwrite(str(HERE / f'GUIBG-classic-{width}x{height}.png'), np.dstack([image, alpha]))
    kept = image[y:y + 768, x:x + 1024][alpha[y:y + 768, x:x + 1024] > 0] == ring[alpha[y:y + 768, x:x + 1024] > 0]
    print(f'{width}x{height}, frame pixels identical to the mended frame: {kept.all()}')


if __name__ == '__main__':
    main()
