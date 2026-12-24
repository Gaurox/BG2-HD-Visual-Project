"""3400 x 2400 RGBA version (size and opening of the current GUIBG) from the x4 picture."""
from pathlib import Path
import cv2
import numpy as np
HERE = Path(__file__).parent
CURRENT = HERE.parent / 'background-imagegen-20261127-v1/BCKGRND-ImageGen-3400x2400-REF.png'
big = cv2.imread(str(HERE / 'seedvr/GUIBG-classic-g1-v2-seedvr7b-x4-8608x6072.png'), cv2.IMREAD_UNCHANGED).astype(np.float32)
weight = big[..., 3:] / 255
small = cv2.resize(np.dstack([big[..., :3] * weight, weight]), (3400, 2400), interpolation=cv2.INTER_AREA)
rgb = small[..., :3] / np.maximum(small[..., 3:], 1e-3)
alpha = cv2.imread(str(CURRENT), cv2.IMREAD_UNCHANGED)[..., 3]
print('current alpha levels', np.unique(alpha)[:6], 'pixels differing from ours', int(((small[..., 3] > .5) != (alpha > 127)).sum()))
out = np.dstack([np.clip(rgb + .5, 0, 255), np.where(small[..., 3] > .5, 255, 0)]).astype(np.uint8)
out[out[..., 3] == 0] = 0
cv2.imwrite(str(HERE / 'GUIBG-classic-v2-3400x2400.png'), out)
