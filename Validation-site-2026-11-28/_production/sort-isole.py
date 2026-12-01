"""Export the accepted Fireball impact as two aligned, alpha-preserving atlases."""
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parents[1] / "Test-sort-isole"
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
from bam_export import decode_bam, native_palette_alpha
from export_bam_frames import read_bam


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def trim(image, centre):
    box = image.getchannel("A").getbbox()
    return (image.crop(box), box[0] - centre[0], box[1] - centre[1]) if box else None


def make_atlas(frames, name, ratio, origin, output=OUT):
    visible = sorted((i for i, row in enumerate(frames) if row), key=lambda i: -frames[i][0].height)
    width = max(
        max(frames[i][0].width for i in visible),
        math.ceil(math.sqrt(sum(frames[i][0].width * frames[i][0].height for i in visible))),
    )
    records = [None] * len(frames)
    x = y = row_height = 0
    for i in visible:
        image, px, py = frames[i]
        w, h = image.size
        if x + w > width:
            x, y, row_height = 0, y + row_height, 0
        records[i] = [x, y, w, h, px * ratio - origin[0], py * ratio - origin[1]]
        row_height = max(row_height, h)
        x += w
    atlas = Image.new("RGBA", (width, y + row_height))
    for i in visible:
        x, y, _, _, _, _ = records[i]
        atlas.paste(frames[i][0], (x, y))
    asset = output / f"{name}.webp"
    atlas.save(asset, "WEBP", lossless=True, method=4, exact=True)
    with Image.open(asset) as result:
        assert result.convert("RGBA").tobytes() == atlas.tobytes()
    return {"image": asset.name, "frames": records, "scale": ratio, "sha256": sha(asset.read_bytes())}


def main():
    selection = load(ROOT / "effects/index/selections/SPFIREPI.json")
    source = ROOT / selection["source"]["path"]
    assert sha(source.read_bytes()) == selection["source"]["sha256"]
    contract = selection["contract"]
    path = (ROOT / selection["run_descriptor"]["path"]).parent / "02-interpolation"
    info = load(path / "manifest.json")
    assert info["scale"] == 4 and info["rgb_encoding"] == "premultiplied"
    timing = contract["timeline"]
    assert all(info["timing"][key] == value for key, value in timing.items() if key in info["timing"])
    data = read_bam(source)
    original, rgb, transparent = decode_bam(data)
    alpha = native_palette_alpha(data, transparent)
    vanilla = []
    for i in contract["cycles"][0]["frame_indices"]:
        index, cx, cy, _ = original[i]
        rgba = np.dstack((rgb[index], alpha[index]))
        rgba[rgba[..., 3] == 0] = 0
        vanilla.append(trim(Image.fromarray(rgba), (cx, cy)))
    hd = []
    for index in timing["timeline_frame_indices"]:
        row = info["frames"][index]
        raw = (path / row["raw_rgba_x4"]).read_bytes()
        assert sha(raw) == row["raw_rgba_x4_sha256"]
        w, h = row["physical_size_x4"]
        rgba = np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 4).copy()
        a = rgba[..., 3:4].astype(np.uint16)
        rgba[..., :3] = np.minimum(255, (rgba[..., :3].astype(np.uint16)*255 + a//2) // np.maximum(a, 1))
        hd.append(trim(Image.fromarray(rgba), tuple(4*c for c in row["centre_x1"])))
    native_fps, fps = timing["native_fps"][0], timing["target_fps"][0]
    assert len(hd) * native_fps == len(vanilla) * fps

    bounds = [(x*k, y*k, (x+im.width)*k, (y+im.height)*k)
              for k, clip in ((4, vanilla), (1, hd)) for row in clip if row
              for im, x, y in [row]]
    left, top = [math.floor(min(b[i] for b in bounds)/4)*4-20 for i in (0, 1)]
    right, bottom = [math.ceil(max(b[i] for b in bounds)/4)*4+20 for i in (2, 3)]
    OUT.mkdir(exist_ok=True)
    metadata = {
        "width": right-left, "height": bottom-top, "fps": fps, "nativeFps": native_fps,
        "vanilla": make_atlas(vanilla, "vanilla", 4, (left, top)),
        "hd": make_atlas(hd, "hd", 1, (left, top)),
    }
    template = Path(__file__).with_name("sort-isole.html").read_text(encoding="utf-8")
    (OUT / "index.html").write_text(template.replace("/* DATA */", json.dumps(metadata)),
                                  encoding="utf-8")
    print(f"{len(vanilla)} vanilla, {len(hd)} HD, {metadata['width']} × {metadata['height']}")


if __name__ == "__main__":
    main()
