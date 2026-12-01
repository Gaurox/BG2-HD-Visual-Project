"""Measure bridge-cylinder phase from the two native 30 fps recordings."""
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from scipy.signal import find_peaks

HERE = Path(__file__).resolve().parent
DESKTOP = Path("C:/Users/Adrien/Desktop")
SOURCES = {"hd": ("S1.mp4", 0, 23), "vanilla": ("s2.mp4", 2, 24)}
POLYGON = [(1004, 989), (1713, 493), (1833, 464), (1952, 538),
           (1998, 662), (1840, 802), (1246, 1225), (1135, 1215), (1035, 1130)]


def sample(filename, x, y):
    raw = subprocess.check_output([
        "ffmpeg", "-v", "error", "-i", str(DESKTOP / filename), "-an", "-vf",
        f"format=gray,crop=2558:1368:{x}:{y},scale=640:342:flags=area",
        "-f", "rawvideo", "-pix_fmt", "gray", "-",
    ])
    return np.frombuffer(raw, np.uint8).reshape(-1, 342, 640)


def descriptors():
    mask = Image.new("1", (640, 342))
    ImageDraw.Draw(mask).polygon([(x/4, y/4) for x,y in POLYGON], fill=1)
    xs, ys = np.meshgrid(np.arange(640), np.arange(342))
    mask = np.asarray(mask)
    fields = [mask, mask & (xs < 330), mask & (xs >= 330) & (xs < 420), mask & (xs >= 420)]
    frames = []
    for filename, x, y in SOURCES.values():
        data = sample(filename, x, y)
        x0, x1, y0, y1 = 245, 505, 112, 309
        focus = data[:, y0:y1, x0:x1].astype(np.float32)
        softened = gaussian_filter(focus, (0, .85, .85))
        motion = softened - np.median(softened, axis=0)
        frames.append((motion, softened.var(0)))
    weight = np.sqrt(np.minimum(frames[0][1], frames[1][1]))
    weight = np.minimum(weight, np.percentile(weight, 95))
    return [[(motion * weight)[:, field[y0:y1, x0:x1]] for motion, _ in frames]
            for field in fields]


def similarity(a, b):
    a = a / np.maximum(np.linalg.norm(a, axis=1, keepdims=True), 1e-6)
    b = b / np.maximum(np.linalg.norm(b, axis=1, keepdims=True), 1e-6)
    return a @ b.T


def main():
    desc = descriptors()
    for label, trace in zip(SOURCES, desc[0]):
        auto = similarity(trace, trace)
        recurrence = np.array([np.mean(np.diag(auto, k=i)) for i in range(1, 290)])
        peaks, _ = find_peaks(recurrence, prominence=.10)
        report = [(int(i)+1, round(float(recurrence[i]),3)) for i in peaks]
        print(label, report)
    pair = np.mean([similarity(a,b) for a,b in desc], axis=0)
    np.save(HERE/"correlation.npy", pair)
    peaks = [(int(i), round(float(np.diag(pair, i).mean()),3))
             for i in range(-275, 276)]
    peaks.sort(key=lambda item:item[1],reverse=True)
    print("Offsets", peaks[:16])
    for i in range(20, 80):
        j = int(np.argmax(pair[i]))
        print(i, j, round(float(pair[i,j]), 3))


if __name__ == "__main__":
    main()
