"""Produce the ground-item xBR x2 batch (no colour blending) and a lossless comparison sheet.

Same source contract as build_ground_icon_reboutcx_x2.py: native BAM, cyan index 1 masked.
xBR is the Scalepix implementation used for the world creature sprites (blend off), so every
x2 pixel is a native pixel and alpha stays binary. Geometry: x2 size, centres x2.
"""

import argparse
import struct
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from build_ground_icon_reboutcx_x2 import ROOT, evidence, read_inventory, sha256, write_json
from workspace_paths import resolve_path_reference

ADAPTER = Path(__file__).resolve().with_name("xbr2x_batch.js")
REBOUTCX_RUN = ROOT / "icons/batches/item-ground-reboutcx-x2-20261122-v1"
SHEET_ASSETS = ("GSW1H01", "GSACK01", "GPLAT01", "GBOW01", "GCLCK02",
                "GHELM01", "GPOTN01", "GSHLD05", "GWINGS01", "GMISC80")


def load_sources(resources):
    from bam_export import decode_bam, native_palette_alpha
    from export_bam_frames import read_bam

    sources, inputs = {}, []
    for resource in resources:
        asset = resource["resref"]
        path = ROOT / resource["extracted_path"]
        record = evidence(path, f"{asset}:source-bam")
        if record["sha256"].upper() != resource["source_sha256"].upper():
            raise ValueError(f"{asset}: source BAM hash differs from inventory")
        inputs.append(record)
        data = read_bam(path)
        frames, palette, transparent = decode_bam(data)
        [(indices, centre_x, centre_y, _)] = frames
        if transparent != 0 or tuple(palette[1]) != (0, 255, 255):
            raise ValueError(f"{asset}: unexpected transparent or outline palette index")
        alpha_palette = native_palette_alpha(data, transparent)
        alpha_palette[1] = 0
        alpha = alpha_palette[indices]
        if set(np.unique(alpha)) != {0, 255}:
            raise ValueError(f"{asset}: expected a binary body mask")
        rgb = palette[indices].copy()
        rgb[alpha == 0] = palette[transparent]  # cyan outline becomes plain background
        sources[asset] = {"rgba": np.dstack((rgb, alpha)).astype(np.uint8),
                          "center": [int(centre_x), int(centre_y)]}
    return sources, inputs


def run_xbr(sources):
    scalepix = resolve_path_reference("config://mmpx_scalepix", required=True)
    payload = bytearray(b"XBR2BAT\0") + struct.pack("<I", len(sources))
    for source in sources.values():
        height, width, _ = source["rgba"].shape
        payload += struct.pack("<III", width, height, width * height * 4) + source["rgba"].tobytes()
    result = subprocess.run(["node", str(ADAPTER), str(scalepix), "legacy-xbr2x"],
                            input=bytes(payload), capture_output=True, check=False)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace"))
    raw = result.stdout
    if raw[:8] != b"XBR2OUT\0" or struct.unpack_from("<I", raw, 8)[0] != len(sources):
        raise RuntimeError("invalid xBR batch output")
    offset, outputs = 12, {}
    for asset in sources:
        width, height, count = struct.unpack_from("<III", raw, offset)
        offset += 12
        outputs[asset] = np.frombuffer(raw[offset:offset + count], np.uint8).reshape(height, width, 4).copy()
        offset += count
    if offset != len(raw):
        raise RuntimeError("trailing xBR output bytes")
    return scalepix, outputs


def build_sheet(run, sources):
    zoom, pad, label_h = 3, 14, 30
    columns = ("Vanilla ×1 (nearest)", "ReboutCX lissé ×2 (actuel)", "xBR ×2 (nouveau)")
    images = {}
    for asset in SHEET_ASSETS:
        native = Image.fromarray(sources[asset]["rgba"], "RGBA")
        reboutcx = Image.open(REBOUTCX_RUN / "assets" / asset / "reboutcx-lisse-x2.png").convert("RGBA")
        xbr = Image.open(run / "assets" / asset / "xbr-x2.png").convert("RGBA")
        size = (native.width * 2 * zoom, native.height * 2 * zoom)
        images[asset] = [img.resize(size, Image.Resampling.NEAREST) for img in
                         (native.resize(xbr.size, Image.Resampling.NEAREST), reboutcx, xbr)]
    cell_w = max(img[0].width for img in images.values()) + 2 * pad
    row_h = [images[asset][0].height + 2 * pad + label_h for asset in SHEET_ASSETS]
    left, top, margin = 190, 140, 24
    sheet = Image.new("RGB", (left + 3 * cell_w + margin, top + sum(row_h) + margin), "#181b20")
    draw = ImageDraw.Draw(sheet)
    title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 40)
    body = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 22)
    label = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 22)
    draw.text((margin, 14), "Objets au sol · ReboutCX lissé ×2 vs xBR ×2", font=title, fill="#f2f4f6")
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
    scalepix, upscaled = run_xbr(sources)
    geometry, outputs = {}, []
    for asset, rgba in upscaled.items():
        native = sources[asset]
        height, width, _ = native["rgba"].shape
        if rgba.shape != (height * 2, width * 2, 4) or not set(np.unique(rgba[..., 3])) <= {0, 255}:
            raise ValueError(f"{asset}: unexpected xBR geometry or non-binary alpha")
        output = run / "assets" / asset / "xbr-x2.png"
        output.parent.mkdir(parents=True)
        Image.fromarray(rgba, "RGBA").save(output)
        outputs.append(evidence(output, f"{asset}:xbr-x2-rgba"))
        geometry[asset] = {"native_size": [width, height], "native_center": native["center"],
                           "x2_size": [width * 2, height * 2],
                           "x2_center": [c * 2 for c in native["center"]]}
    write_json(run / "geometry.json", geometry)
    outputs.append(evidence(run / "geometry.json", "geometry"))
    outputs.append(evidence(build_sheet(run, sources), "comparison-sheet"))
    script = Path(__file__).resolve()
    write_json(run / "run.json", {
        "$schema": "docs/workspace-run.schema.json", "schema_version": 1,
        "run_id": run_id, "domain": "icons", "asset_ids": list(geometry),
        "pipeline": {"id": "item-ground-xbr-x2", "recipe_path": script.relative_to(ROOT).as_posix(),
                     "recipe_sha256": sha256(script), "version": "1"},
        "inputs": inputs + [{"role": "scalepix", "path": scalepix.name, "sha256": sha256(scalepix)},
                            evidence(ADAPTER, "xbr-adapter")],
        "outputs": outputs,
        "provenance": {"created_at_utc": started, "generator": script.name,
                       "command": ["python", "-B", script.relative_to(ROOT).as_posix(), run_id]},
        "result": {"status": "completed", "sealed": True,
                   "completed_at_utc": datetime.now(timezone.utc).isoformat(),
                   "notes": "Scalepix xBR2X sans mélange, contour cyan masqué, alpha binaire. Calque de surbrillance non produit."},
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
