"""Identify vanilla or HD on settled images using stable, discriminating reference pixels."""

import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "map-opening-verification-20261126-v1"))
from qa_visuelle import load, masks


def classify(root, label, prefix, area, stage):
    def picture(trial):
        return load(root / f"{trial}-{stage}.png").astype(np.int16)

    hd1, hd2, low1, low2 = [picture(mode + prefix + "_" + n) for mode in ("h", "v") for n in ("a", "b")]
    sample = picture(label)
    is_map = stage.startswith("map")
    regions = masks(hd1.astype(np.uint8), is_map, area)
    keep = ((regions["inside"] | regions["visible_outside_edge"]) & ~regions["ui"]
            if is_map else regions["terrain_visible"])
    # Remove moving pixels in both controls, and pixels where the difference is too small.
    for one, two in ((hd1, hd2), (low1, low2)):
        keep &= np.abs(one-two).max(axis=2) <= 3
    keep &= np.abs(hd1-low1).max(axis=2) >= 8
    if keep.sum() < 100:
        raise ValueError(f"{label}/{stage}: too few discriminating pixels")
    d_hd = np.abs(sample[keep] - hd1[keep]).mean(axis=1)
    d_low = np.abs(sample[keep] - low1[keep]).mean(axis=1)
    return dict(pixels=int(keep.sum()), closer_hd_pct=round(100 * float((d_hd < d_low).mean()), 2),
                closer_stock_pct=round(100 * float((d_low < d_hd).mean()), 2))


def panned_terrain(root, label):
    def samples(trial):
        cap = root / (trial + "-zone")
        events = json.loads((cap / "events.json").read_text())["events"]
        again = next(e["qpc"] for e in events if e["label"] == "zone2")
        with np.load(cap / "frames.npz", allow_pickle=False) as f:
            span = f["span"]
            keep = np.flatnonzero((span[:, 0] >= again-350_000_000) & (span[:, 1] <= again-120_000_000))
            assert len(keep) >= 5
            return f["im"][keep, 28:165, 34:350].astype(np.int16)

    hd, stock, trial = [samples(name) for name in ("c10_pan", "v10_pan", label)]
    h, s, t = (np.median(x, axis=0) for x in (hd, stock, trial))
    keep = (np.ptp(hd, axis=0) <= 3) & (np.ptp(stock, axis=0) <= 3) & (np.abs(h-s) >= 10)
    assert keep.sum() >= 100
    dh, ds = np.abs(t[keep]-h[keep]), np.abs(t[keep]-s[keep])
    return dict(pixels=int(keep.sum()), closer_hd_pct=round(100*float((dh<ds).mean()), 2),
                closer_stock_pct=round(100*float((ds<dh).mean()), 2))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument("labels", nargs="+")
    args = cli.parse_args()
    results = {}
    for label in args.labels:
        meta = json.loads((args.root / f"{label}-meta.json").read_text())
        stages = ("terrain", "map1") if meta.get("pan") else ("terrain", "map1", "map2", "return")
        results[label] = {stage: classify(args.root, label, meta["area"][2:4], meta["area"], stage)
                          for stage in stages}
        if meta.get("pan"):
            results[label]["terrain_after_recenter_and_first_close"] = panned_terrain(args.root, label)
    print(json.dumps(results, indent=2))
