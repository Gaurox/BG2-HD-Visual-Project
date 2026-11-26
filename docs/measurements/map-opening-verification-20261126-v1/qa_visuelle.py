"""Compare settled 1200x642 map and terrain snapshots, with same-setting controls."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from PIL import Image


def load(path):
    with Image.open(path) as image:
        if image.size != (1200, 642):
            raise ValueError(f"{path}: expected 1200x642")
        return np.asarray(image.convert("RGB"), dtype=np.uint8)


def view_box(im):
    """Outer edges of the two long green dotted lines, inclusive coordinates."""
    r, g, b = im.astype(np.int16).transpose(2, 0, 1)
    green = (g > 70) & (g > 2 * r + 20) & (g > 2 * b + 20)
    green[:76] = green[:, :68] = green[:, 1133:] = False
    rows, cols = green.sum(axis=1), green.sum(axis=0)
    ys = np.flatnonzero(rows >= max(20, rows.max() * 0.45))
    xs = np.flatnonzero(cols >= max(12, cols.max() * 0.55))
    if len(xs) < 2 or len(ys) < 2:
        return None
    x, xx, y, yy = xs[0], xs[-1], ys[0], ys[-1]
    if xx - x < 30 or yy - y < 20 or len(xs) > 10 or len(ys) > 10:
        return None
    return tuple(map(int, (x, y, xx, yy)))


def masks(im, is_map, area):
    y, x = np.ogrid[:642, :1200]
    def rect(left, top, right, bottom):
        return (x >= left) & (x < right) & (y >= top) & (y < bottom)
    ui = ~rect(68, 0, 1133, 642)
    if is_map:
        ui |= rect(351, 0, 905, 77)
        box = view_box(im)
        if box is None:
            raise ValueError("green map viewport absent from reference")
        a, b, c, d = box
        core = rect(a+2, b+2, c-1, d-1)
        rim = rect(a-2, b-2, c+3, d+3)
        outer = rect(a-14, b-14, c+15, d+15)
        return {"ui": ui, "inside": core, "green_edge": rim & ~core,
                "outer_ring_12px": outer & ~rim & ~ui, "outside_edge_all": ~ui & ~rim,
                "visible_outside_edge": (im.max(axis=2) > 16) & ~ui & ~rim}
    ui |= rect(243, 550, 956, 642) | rect(365, 498, 834, 546)
    regions = {"ui": ui, "terrain_all": ~ui, "terrain_visible": (im.max(axis=2) > 16) & ~ui}
    if area == "AR0700":
        regions["fountain_basin"] = rect(198, 242, 366, 353)
    return regions


def pairs(metas):
    stages = (("map1", "map2"), ("terrain", "return"))
    for trial, meta in metas.items():
        for a, b in stages:
            yield "within_run", (trial, a), (trial, b)
    for a, b in combinations(metas, 2):
        delta = [k for k in ("renderer", "zoom", "bc1") if metas[a][k] != metas[b][k]]
        if len(delta) > 1:
            continue
        for group in stages:
            for stage in group:
                yield delta[0] if delta else "repeat_run", (a, stage), (b, stage)


def differences(a, b):
    return np.abs(a.astype(np.int16) - b)


def box_text(box):
    return "" if box is None else "/".join(map(str, box))


def inspect(root, metas):
    area = next(iter(metas.values()))["area"]
    images = {(trial, s): load(root / f"{trial}-{s}.png") for trial in metas
              for s in ("terrain", "map1", "map2", "return")}
    # Use the historical renderer when available and BC3 as the visual envelope for BC1.
    controls = [t for t, m in metas.items() if not m["bc1"]]
    if not controls:
        raise ValueError(f"{area}: include a BC3 control")
    if any(metas[t]["renderer"] == "orig" for t in controls):
        controls = [t for t in controls if metas[t]["renderer"] == "orig"]
    first = controls[0]
    all_pairs = list(pairs(metas))
    for is_map, reference_stage in [(True, "map1"), (False, "terrain")]:
        regions = masks(images[first, reference_stage], is_map, area)
        selected = [p for p in all_pairs if p[1][1].startswith("map") == is_map]
        envelope = np.zeros((642, 1200), np.uint8)
        count = 0
        for kind, left, right in selected:
            if kind in ("within_run", "repeat_run") and left[0] in controls and right[0] in controls:
                # Pixelwise largest observed RGB difference among within-setting control pairs.
                np.maximum(envelope, differences(images[left], images[right]).max(axis=2), out=envelope, casting="unsafe")
                count += 1
        stats = {}
        for ident, image in images.items():
            if ident[1].startswith("map") != is_map:
                continue
            lit = image.max(axis=2) > 16
            stats[ident] = (int(lit.sum()), int((lit & ~regions["ui"]).sum()),
                            box_text(view_box(image)) if is_map else "")
        for kind, left, right in selected:
            diff = differences(images[left], images[right])
            worst = diff.max(axis=2)
            excess = worst > envelope.astype(np.int16) + 8
            for name, region in regions.items():
                values = worst[region]
                yy, xx = np.nonzero(region & excess)
                excess_box = (xx.min(), yy.min(), xx.max(), yy.max()) if len(xx) else None
                yield dict(area=area, contrast=kind, left=left[0], left_stage=left[1],
                           right=right[0], right_stage=right[1], region=name, pixels=len(values),
                           changed=int(np.count_nonzero(values)), max_rgb=int(values.max(initial=0)),
                           mae_rgb=round(float(diff[region].mean()), 5) if len(values) else None,
                           above_8=int(np.count_nonzero(values > 8)), beyond_controls_plus8=len(xx),
                           beyond_bbox_xyxy=box_text(excess_box), control_pairs=count,
                           left_lit=stats[left][0], right_lit=stats[right][0],
                           left_scene_lit=stats[left][1], right_scene_lit=stats[right][1],
                           left_green_xyxy=stats[left][2], right_green_xyxy=stats[right][2])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("labels", nargs="+")
    p.add_argument("--csv", type=Path, help="new file, default stdout")
    args = p.parse_args()
    by_area = defaultdict(dict)
    for label in args.labels:
        meta = json.loads((args.root / f"{label}-meta.json").read_text(encoding="utf-8-sig"))
        by_area[meta["area"]][label] = meta
    rows = [r for group in by_area.values() for r in inspect(args.root, group)]
    out = args.csv.open("x", encoding="utf-8", newline="") if args.csv else sys.stdout
    try:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    finally:
        if args.csv:
            out.close()


if __name__ == "__main__":
    main()
