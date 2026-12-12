"""AR2800 GATE02 night ratio v2: detailed (N+6)/(D+6) ratio outside the gate sweep,
heavily blurred ratio (sigma 28 x4 px) inside it, so the open-gate base tiles do not
imprint a ghost on the moving gate. Sweep = per-pixel max-min over open.mp4 frames."""
import subprocess, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, binary_dilation
run = Path(sys.argv[1]); video = Path(sys.argv[2]); out = Path(sys.argv[3]); W, H = 1920, 2560
D = np.asarray(Image.open(run / "ar2800-day.png")).astype(np.float32)
N = np.asarray(Image.open(run / "ar2800-night.png")).astype(np.float32)
raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(video), "-vf", "format=gray", "-f", "rawvideo", "-"])
fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W)
span = fr.max(0).astype(np.int16) - fr.min(0)
sweep = binary_dilation(gaussian_filter(span.astype(np.float32), 2) > 18, iterations=24)
w = np.clip(gaussian_filter(sweep.astype(np.float32), 16) * 1.4, 0, 1)[..., None]
detail = np.clip(gaussian_filter((N + 6) / (D + 6), (1.5, 1.5, 0)), 0, 2)
smooth = np.clip(gaussian_filter(N, (28, 28, 0)) + 6, 0, None) / (gaussian_filter(D, (28, 28, 0)) + 6)
ratio = np.clip(detail * (1 - w) + smooth * w, 0, 2)
b = np.uint8(np.clip(np.rint(ratio * 127.5), 0, 255))
out.write_bytes(np.dstack([b[..., 2], b[..., 1], b[..., 0], np.full((H, W), 255, np.uint8)]).tobytes())
np.save(run / "ratio-v2.npy", ratio.astype(np.float32)); Image.fromarray(np.uint8(w[..., 0] * 255)).save(run / "sweep-v2.png")
print("sweep coverage", float(w.mean()))
