"""Mend the splices BioWare left when stretching the 800 x 600 frame (STON08*) to 1024 x 768 (STON10*).

Each side was cut in two and the halves butted together. Both halves are prolonged with the STON08 picture they
come from, then joined along the least visible path instead of a straight cut: right and bottom sides.
Left and top are the same pictures turned by 180 degrees, so their joins are taken from the mended right and bottom;
the left side is 12 rows shorter between its eyes, absorbed by a slight local squeeze. Everything else is untouched.
"""
from pathlib import Path
import cv2
import numpy as np

SOURCE = Path(__file__).parent / 'source'
# side: first half ends, second half starts, shifts into STON08 of each half, limits of the search (between the two eyes / knots)
JOINS = {'R': (380, 381, 0, -168, 322, 470), 'B': (509, 510, -80, -304, 446, 578)}
SQUEEZE = 326, 418          # left side: rows where 12 rows are absorbed, clear of the two eyes


def path_down(cost, reach=3):
    """Cheapest line across the side (one row per column), moving at most `reach` rows between columns."""
    total, back = cost[:, 0].copy(), []
    for x in range(1, cost.shape[1]):
        options = np.full((2 * reach + 1, len(total)), np.inf)
        for i, step in enumerate(range(-reach, reach + 1)):
            moved = np.roll(total, step) + .6 * abs(step) * cost[:, x]
            if step > 0: moved[:step] = np.inf
            if step < 0: moved[step:] = np.inf
            options[i] = moved
        back.append(options.argmin(0) - reach)
        total = options.min(0) + cost[:, x]
    rows = [int(total.argmin())]
    for steps in reversed(back):
        rows.append(rows[-1] - int(steps[rows[-1]]))
    return np.array(rows[::-1])


def mend(side, original, join):
    end, start, shift_a, shift_b, low, high = join
    rows = np.arange(low, high)
    a, b = original[rows + shift_a].copy(), original[rows + shift_b].copy()
    for part, shift, real in ((a, shift_a, slice(end - 40, end)), (b, shift_b, slice(start, start + 40))):
        index = np.arange(real.start, real.stop)
        gain = side[index].mean((0, 1)) / original[index + shift].mean((0, 1))   # STON10 is toned slightly differently
        part *= gain
    a[:end - low] = side[low:end]
    b[start - low:] = side[start:high]
    blur = lambda i: cv2.GaussianBlur(i, (0, 0), 1)
    edges = lambda i: np.abs(np.gradient(i, axis=0)).sum(2) + np.abs(np.gradient(i, axis=1)).sum(2)
    cost = blur(np.abs(a - b)).sum(2) ** 1.5 + 2 * np.abs(edges(blur(a)) - edges(blur(b))) + 1
    cut = path_down(cost)
    mask = np.clip((np.arange(len(rows))[:, None] - cut[None] + 1.5) / 3, 0, 1)[..., None]
    result = side.copy()
    result[low:high] = a * (1 - mask) + b * mask
    return result, cut + low


def main():
    ring = cv2.imread(str(SOURCE / 'STON10-assemble-1024x768.png')).astype(np.float32)
    for name, join in JOINS.items():
        original = cv2.imread(str(SOURCE / f'STON08{name}.png')).astype(np.float32)
        turned = name in 'TB'
        area = {'L': np.s_[:, :80], 'R': np.s_[:, 944:], 'T': np.s_[:60], 'B': np.s_[708:]}[name]
        side = ring[area].transpose(1, 0, 2) if turned else ring[area]
        side, cut = mend(side, original.transpose(1, 0, 2) if turned else original, join)
        ring[area] = side.transpose(1, 0, 2) if turned else side
        print(name, 'joined between', cut.min(), 'and', cut.max())
    panel = ring[717:734]                                 # a gold patch was pasted square into the purple panel: same hue on both sides
    tone = panel[:, 512:545].mean((0, 1)) / panel[:, 478:509].mean((0, 1))
    panel[:, 477:510] *= 1 + (tone - 1) * np.r_[.5, np.ones(31), .5][None, :, None]
    turned = ring[::-1, ::-1].copy()
    first, last = SQUEEZE
    rows = np.arange(first, last, dtype=np.float32)
    t = (rows - first) / (last - first)
    rows += -12 * (1 - t * t * (3 - 2 * t))
    grid = np.meshgrid(np.arange(80, dtype=np.float32), rows)
    ring[first:last, :80] = cv2.remap(turned[:, :80], grid[0], grid[1], cv2.INTER_LANCZOS4)
    ring[:60, 446:578] = turned[:60, 446:578]
    cv2.imwrite(str(SOURCE / 'STON10-repare-1024x768.png'), np.clip(ring + .5, 0, 255).astype(np.uint8))


if __name__ == '__main__':
    main()
