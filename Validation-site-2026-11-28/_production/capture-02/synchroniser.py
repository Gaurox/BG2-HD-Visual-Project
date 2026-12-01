"""Rank all frame pairs from the two AR0603 recordings for the gallery."""
import itertools
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter

HERE = Path(__file__).resolve().parent
DESKTOP = Path("C:/Users/Adrien/Desktop")
SOURCES = {"hd": DESKTOP / "S1.mp4", "vanilla": DESKTOP / "s2.mp4"}
ACTORS = [
    (1028, 75, 1208, 349), (790, 255, 949, 542), (901, 450, 1037, 722),
    (1113, 326, 1290, 557), (1378, 258, 1595, 554), (1228, 491, 1395, 801),
]
LIGHTS = [(1692, 435, 2078, 774), (840, 1023, 1172, 1328), (2250, 28, 2559, 335)]


def video_frames(path):
    data = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(path), "-an", "-vf", "scale=640:348:flags=area",
        "-pix_fmt", "rgb24", "-f", "rawvideo", "-",
    ])
    return np.frombuffer(data, dtype=np.uint8).reshape(-1, 348, 640, 3)


def distance(hd, vanilla, box, light=False):
    x0, y0, x1, y1 = (v // 4 for v in box)
    features = []
    for clip in (hd, vanilla):
        area = clip[:, y0:y1, x0:x1].astype(np.float32)
        sigma = 2.5 if light else .65
        area = gaussian_filter(area, (0, sigma, sigma, 0))
        features.append(area - np.median(area, axis=0))
    a, b = features
    weight = np.sqrt(np.minimum(a.var(0), b.var(0)))
    weight = np.minimum(weight, np.percentile(weight, 98))
    weight /= max(1.0, weight.mean())
    a = (a * weight).reshape(len(a), -1)
    b = (b * weight).reshape(len(b), -1)
    cost = (a*a).sum(1)[:, None] + (b*b).sum(1)[None, :] - 2*(a @ b.T)
    return np.maximum(0, cost) / np.median(cost)


def main():
    hd, vanilla = (video_frames(path) for path in SOURCES.values())
    actors = np.stack([distance(hd, vanilla, box) for box in ACTORS])
    lights = np.stack([distance(hd, vanilla, box, light=True) for box in LIGHTS])
    score = actors.mean(0) + .22*actors.max(0) + .23*lights.mean(0)
    # The title tooltip briefly enters the game canvas near the end of the HD take.
    score[275:, :] = np.inf
    shortlist = []
    for flat_index in np.argsort(score, axis=None):
        i, j = map(int, np.unravel_index(flat_index, score.shape))
        if any(abs(i - p["hd"]) <= 5 and abs(j - p["vanilla"]) <= 5 for p in shortlist):
            continue
        shortlist.append({"hd": i, "vanilla": j, "score": round(float(score[i, j]), 4),
                          "actors": actors[:, i, j].round(3).tolist(),
                          "lights": lights[:, i, j].round(3).tolist()})
        if len(shortlist) == 18:
            break
    (HERE / "paires.json").write_text(json.dumps(shortlist, indent=2), encoding="utf-8")
    for k, match in enumerate(shortlist):
        print(k, match["hd"], match["vanilla"], match["score"])


if __name__ == "__main__":
    main()
