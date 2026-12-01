import json
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parents[1]
SITE = Path("G:/AI/bg2-hd-website")
cv2.setNumThreads(4)
sift = cv2.SIFT_create(500, contrastThreshold=.015)


def features(img, width):
    k = width / img.shape[1]
    gray = cv2.cvtColor(cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA),
                        cv2.COLOR_BGR2GRAY)
    pts, desc = sift.detectAndCompute(gray, None)
    return np.asarray([np.array(p.pt)/k for p in pts], np.float32), desc


def image(path):
    if path.suffix.lower() == ".mp4":
        cap = cv2.VideoCapture(str(path))
        cap.set(cv2.CAP_PROP_POS_MSEC, 1500)
        ok, frame = cap.read()
        cap.release()
        return frame if ok else None
    return cv2.imread(str(path))


items = json.loads((HERE/"_production"/"inventaire-site.json").read_text(encoding="utf-8"))
paths = sorted(HERE.parent.glob("maps/*/rendus-x1/tuiles-principales/*.png"))
paths = [p for p in paths if p.name[:6].upper() == p.parents[2].name.upper()]
loader = {}
blocks = []
anchors = []
owners = []
for i, p in enumerate(paths):
    img = cv2.imread(str(p))
    if img is None:
        continue
    for width in (650, 1050):
        xy, desc = features(img, width)
        if desc is not None:
            blocks.append(desc)
            anchors.extend(xy)
            owners.extend([i]*len(xy))

engine = cv2.FlannBasedMatcher(dict(algorithm=1, trees=5), dict(checks=65))
engine.add([np.concatenate(blocks)])
engine.train()
targets = []
for row in items:
    if row["id"] in (*range(1,11), *range(29,33)):
        targets.append((str(row["id"]), SITE/row["assets"][-1]))
targets += [(p.stem, p) for p in sorted((HERE/"images").glob("*.png")) if not p.stem.startswith("ui-")]
for label, path in targets:
    img = image(path)
    if img is None:
        continue
    query = [features(img, width) for width in (220, 340, 480, 700, 910)]
    pts = np.concatenate([p for p,d in query if d is not None])
    desc = np.concatenate([d for p,d in query if d is not None])
    matches = engine.knnMatch(desc, k=5)
    groups = {}
    for m in matches:
        for v in m:
            candidate = owners[v.trainIdx]
            groups.setdefault(candidate, []).append(v)
    result = []
    for owner, vals in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:20]:
        pairs = sorted(vals, key=lambda p:p.distance)
        pairs = list({p.queryIdx: p for p in pairs[::-1]}.values())
        a = np.asarray([pts[p.queryIdx] for p in pairs])
        b = np.asarray([anchors[p.trainIdx] for p in pairs])
        if len(a) < 4:
            continue
        mat, mask = cv2.estimateAffinePartial2D(a,b,ransacReprojThreshold=4, maxIters=1300)
        if mat is None:
            continue
        cx,cy = mat @ [img.shape[1]/2, img.shape[0]/2, 1]
        scale = float(mat[0,0])
        if .08 < scale < 3 and abs(mat[0,1]) < scale * .08:
            result.append((int(mask.sum()), paths[owner].parents[2].name, round(cx),round(cy),
                           round(scale,4)))
    print(label, sorted(result, reverse=True)[:4], flush=True)
