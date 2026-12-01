"""Build the AR2804 waterfall matte and matching BGRA endpoints."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

source, references, output = (Path(arg) for arg in sys.argv[1:])
width = height = 1664
output.mkdir(exist_ok=True, parents=True)
start, end = [
    np.asarray(Image.open(path).convert("RGB"), dtype=np.int16)
    for path in (
        references / "AR2804-Bassin-264mp-v1-start.png",
        references / "AR2805-Bassin-264mp-v1-end.png",
    )
]
difference = np.max(np.abs(start - end), axis=2)
moving = ndimage.gaussian_filter(difference.astype(np.float32), sigma=6) >= 15
# Join the two streams to the pool and fill the static islands inside the basin.
grown = ndimage.distance_transform_edt(~moving) <= 24
closed = ndimage.distance_transform_edt(grown) > 24
labels, _ = ndimage.label(closed)
counts = np.bincount(labels.ravel())
counts[0] = 0
assert counts.max() > 0
core = ndimage.binary_fill_holes(labels == counts.argmax())

def smoothstep(t):
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)

# The opaque part covers the full bowl and the water sprites. Feather into the
# matching map art, with a second feather before the source crop runs out.
distance = ndimage.distance_transform_edt(~core)
alpha = 1.0 - smoothstep((distance - 28.0) / 120.0)
original = np.fromfile(source / "matte.alpha", dtype=np.uint8).reshape(height, width)
ys, xs = np.nonzero(original)
y, x = np.ogrid[:height, :width]
edge = np.minimum(
    np.minimum(x - xs.min(), xs.max() - x),
    np.minimum(y - ys.min(), ys.max() - y),
)
alpha *= smoothstep(edge / 132.0)
matte = np.rint(alpha * 255).astype(np.uint8)
matte.tofile(output / "matte.alpha")
for name in ("closed.bgra", "open.bgra"):
    frame = np.fromfile(source / name, dtype=np.uint8).reshape(height, width, 4)
    frame[:, :, 3] = matte
    frame.tofile(output / name)

print(f"Alpha nonzero: {np.mean(matte > 0):.1%}; opaque: {np.mean(matte == 255):.1%}")
print(f"Core alpha >= 95%: {np.mean(matte[core] >= 243):.1%}")
print(f"Old visible footprint: {np.mean(original > 0):.1%}")
