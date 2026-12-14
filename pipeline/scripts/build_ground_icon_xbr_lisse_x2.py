"""Ground items: xBR4X (no blend) + the ReboutCX edge smoothing, reduced to x2.

Same chain as build_ground_icon_reboutcx_x2.py with only the x4 RGB producer swapped:
grey matte input (cyan masked), RGB x4 by Scalepix xBR4X, coverage alpha + softened
silhouette, colours extended at the edge, premultiplied 2x2 reduction to x2.
"""

import argparse
import struct
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_ground_icon_reboutcx_x2 import (
    MATTE, ROOT, SCALE, coverage_alpha, evidence, read_inventory, reduce_x4_to_x2, sha256,
    soften_colors, soften_silhouette, write_json)
from build_ground_icon_xbr_x2 import ADAPTER, REBOUTCX_RUN, SHEET_ASSETS, load_sources
from workspace_paths import resolve_path_reference

XBR_RAW_RUN = ROOT / "icons/batches/item-ground-xbr-x2-20261214-v1"
PAD = 4  # native pixels of grey matte around each sprite


def matte_inputs(sources):
    inputs = {}
    for asset, source in sources.items():
        rgba = source["rgba"]
        height, width, _ = rgba.shape
        canvas = np.empty((height + 2 * PAD, width + 2 * PAD, 4), np.uint8)
        canvas[...] = (*MATTE, 255)
        body = rgba[..., 3] == 255
        canvas[PAD:PAD + height, PAD:PAD + width][body] = rgba[body]
        inputs[asset] = canvas
    return inputs


def run_xbr4(images):
    scalepix = resolve_path_reference("config://mmpx_scalepix", required=True)
    payload = bytearray(b"XBRNBAT\0") + struct.pack("<II", SCALE, len(images))
    for rgba in images.values():
        height, width, _ = rgba.shape
        payload += struct.pack("<III", width, height, width * height * 4) + rgba.tobytes()
    result = subprocess.run(["node", str(ADAPTER), str(scalepix), "xbr4x"],
                            input=bytes(payload), capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace"))
    raw = result.stdout
    if raw[:8] != b"XBRNOUT\0" or struct.unpack_from("<II", raw, 8) != (SCALE, len(images)):
        raise RuntimeError("invalid xBR4X batch output")
    offset, outputs = 16, {}
    for asset in images:
        width, height, count = struct.unpack_from("<III", raw, offset)
        offset += 12
        outputs[asset] = np.frombuffer(raw[offset:offset + count], np.uint8).reshape(height, width, 4)[..., :3].copy()
        offset += count
    if offset != len(raw):
        raise RuntimeError("trailing xBR4X output bytes")
    return scalepix, outputs


def smooth(rgb_x4, alpha_x1):
    height, width = alpha_x1.shape
    p = PAD * SCALE
    rgb = Image.fromarray(rgb_x4[p:p + height * SCALE, p:p + width * SCALE], "RGB")
    mask = Image.fromarray(alpha_x1)
    alpha_nearest = np.asarray(mask.resize(rgb.size, Image.Resampling.NEAREST))
    alpha_soft = soften_silhouette(coverage_alpha(alpha_x1))
    rgba = reduce_x4_to_x2(soften_colors(rgb, alpha_nearest, alpha_soft))
    area = alpha_soft.sum(dtype=float)
    if area <= 0 or abs(rgba[..., 3].sum(dtype=float) * 4 / area - 1) >= 0.002:
        raise ValueError("x2 alpha coverage differs from x4")
    return rgba


def build_sheet(run, sources):
    zoom, pad = 3, 14
    columns = ("Vanilla ×1 (nearest)", "ReboutCX lissé ×2", "xBR ×2 brut", "xBR lissé ×2")
    images = {}
    for asset in SHEET_ASSETS:
        native = Image.fromarray(sources[asset]["rgba"], "RGBA")
        x2 = (native.width * 2, native.height * 2)
        layers = [native.resize(x2, Image.Resampling.NEAREST),
                  Image.open(REBOUTCX_RUN / "assets" / asset / "reboutcx-lisse-x2.png").convert("RGBA"),
                  Image.open(XBR_RAW_RUN / "assets" / asset / "xbr-x2.png").convert("RGBA"),
                  Image.open(run / "assets" / asset / "xbr-lisse-x2.png").convert("RGBA")]
        images[asset] = [img.resize((x2[0] * zoom, x2[1] * zoom), Image.Resampling.NEAREST) for img in layers]
    cell_w = max(img[0].width for img in images.values()) + 2 * pad
    row_h = [images[asset][0].height + 2 * pad + 30 for asset in SHEET_ASSETS]
    left, top, margin = 190, 140, 24
    sheet = Image.new("RGB", (left + len(columns) * cell_w + margin, top + sum(row_h) + margin), "#181b20")
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 40)
    body = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 22)
    label = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 22)
    draw.text((margin, 14), "Objets au sol · ReboutCX lissé vs xBR brut vs xBR lissé", font=title, fill="#f2f4f6")
    draw.text((margin, 66), f"10 / {len(sources)} assets · contour cyan masqué · affichage ×{zoom} nearest du ×2 · PNG sans perte",
              font=body, fill="#c0c8d2")
    for col, name in enumerate(columns):
        draw.text((left + col * cell_w + cell_w // 2, top - 14), name, font=body, fill="#e1e6eb", anchor="mm")
    y = top
    for asset, height in zip(SHEET_ASSETS, row_h):
        native = sources[asset]["rgba"]
        draw.text((margin, y + height // 2), f"{asset}\n{native.shape[1]}×{native.shape[0]}",
                  font=label, fill="#e1e6eb", anchor="lm")
        for col, image in enumerate(images[asset]):
            x = left + col * cell_w
            draw.rounded_rectangle((x + 4, y + 4, x + cell_w - 5, y + height - 5), radius=8, fill="#3a3f45")
            sheet.paste(image, (x + (cell_w - image.width) // 2, y + (height - image.height) // 2), image)
        y += height
    output = run / "planche-comparatif.png"
    sheet.save(output, optimize=True)
    return output


def build(run_id):
    run = ROOT / "icons/batches" / run_id
    run.mkdir(parents=True)
    started = datetime.now(timezone.utc).isoformat()
    sources, inputs = load_sources(read_inventory())
    scalepix, rgb_x4 = run_xbr4(matte_inputs(sources))
    geometry, outputs = {}, []
    for asset, source in sources.items():
        height, width, _ = source["rgba"].shape
        rgba = smooth(rgb_x4[asset], source["rgba"][..., 3].copy())
        if rgba.shape != (height * 2, width * 2, 4):
            raise ValueError(f"{asset}: incorrect x2 geometry")
        output = run / "assets" / asset / "xbr-lisse-x2.png"
        output.parent.mkdir(parents=True)
        Image.fromarray(rgba, "RGBA").save(output)
        outputs.append(evidence(output, f"{asset}:xbr-lisse-x2-rgba"))
        geometry[asset] = {"native_size": [width, height], "native_center": source["center"],
                           "x2_size": [width * 2, height * 2],
                           "x2_center": [c * 2 for c in source["center"]]}
    write_json(run / "geometry.json", geometry)
    outputs.append(evidence(run / "geometry.json", "geometry"))
    outputs.append(evidence(build_sheet(run, sources), "comparison-sheet"))
    script = Path(__file__).resolve()
    write_json(run / "run.json", {
        "$schema": "docs/workspace-run.schema.json", "schema_version": 1,
        "run_id": run_id, "domain": "icons", "asset_ids": list(geometry),
        "pipeline": {"id": "item-ground-xbr4-edge-smooth-x2", "recipe_path": script.relative_to(ROOT).as_posix(),
                     "recipe_sha256": sha256(script), "version": "1"},
        "inputs": inputs + [{"role": "scalepix", "path": scalepix.name, "sha256": sha256(scalepix)},
                            evidence(ADAPTER, "xbr-adapter"),
                            evidence(script.with_name("build_ground_icon_reboutcx_x2.py"), "edge-smoothing-implementation")],
        "outputs": outputs,
        "provenance": {"created_at_utc": started, "generator": script.name,
                       "command": ["python", "-B", script.relative_to(ROOT).as_posix(), run_id]},
        "result": {"status": "completed", "sealed": True,
                   "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                   "notes": "xBR4X sans mélange sur matte gris, lissage ReboutCX identique, réduction x2 en alpha prémultiplié. Calque de surbrillance non produit."},
    })
    print(f"{len(geometry)} assets: {run.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_id")
    args = parser.parse_args()
    if Path(args.run_id).name != args.run_id or not args.run_id.startswith("item-ground-"):
        parser.error("Provide an item-ground-* directory name")
    build(args.run_id)


if __name__ == "__main__":
    main()
