from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import struct
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "pipeline/scripts"))
sys.path.append(str(ROOT / ".tools/potracer"))

from bam_export import decode_bam
from build_spatial_spline_alpha import potrace_alpha
from export_bam_frames import cycle_metadata, read_bam

RUNS = ROOT / "effects/ressources/SPSTONES/runs"
SPATIAL = RUNS / "spstones-seedvr7b-x4-20261017-v1/01-spatial-x4"
TEMPORAL = RUNS / "spstones-apollo30-retimed-strict-20261017-v2/02-interpolation"
MARGIN = 6


def digest(raw):
    return hashlib.sha256(raw).hexdigest().upper()


def read_checked(path, expected):
    raw = path.read_bytes()
    if digest(raw) != expected.upper():
        raise ValueError(f"Source SHA-256 differs: {path}")
    return raw


def carrier(spatial, path):
    raw = read_bam(RUNS.parent / "source.bam")
    frames, palette_rgb, transparent = decode_bam(raw)
    count, cycles, _ = struct.unpack_from("<HBB", raw, 8)
    of, op, ol = struct.unpack_from("<III", raw, 12)
    native_cycles = cycle_metadata(raw, count)
    lookup_length = max(c["lookup_start"] + len(c["frame_indices"]) for c in native_cycles) * 2
    lookup = raw[ol:ol + lookup_length]
    cycle_table = raw[of + count*12:of + count*12 + cycles*4]
    width, height = (value + 2*MARGIN for value in spatial["aligned_canvas_size_x1"])
    anchor, = {tuple(o+c+MARGIN for o,c in zip(f["canvas_offset_x1"], f["centre_x1"]))
               for f in spatial["frames"]}
    palette_offset = 24 + count*12 + len(cycle_table)
    lookup_offset = palette_offset + 1024
    cursor = lookup_offset + len(lookup)
    table, pixels = bytearray(), bytearray()
    for entry, (indices, cx, cy, _) in zip(spatial["frames"], frames, strict=True):
        x, y = (v+MARGIN for v in entry["canvas_offset_x1"])
        assert (x-anchor[0], y-anchor[1]) == (-cx, -cy)
        part = np.full((height, width), transparent, np.uint8)
        h, w = indices.shape
        part[y:y+h, x:x+w] = indices
        table.extend(struct.pack("<HHhhI", width, height, *anchor, cursor | 0x80000000))
        pixels.extend(part.tobytes())
        cursor += width*height
    patched = (struct.pack("<8sHBBIII", b"BAM V1  ", count, cycles, transparent,
                           24, palette_offset, lookup_offset) + table + cycle_table +
               raw[op:op+1024] + lookup + pixels)
    check_frames, check_palette, check_transparent = decode_bam(patched)
    assert np.array_equal(check_palette, palette_rgb) and check_transparent == transparent
    assert cycle_metadata(patched, count) == native_cycles
    for new, old, entry in zip(check_frames, frames, spatial["frames"], strict=True):
        matrix, cx, cy, _ = new
        old_matrix, ox, oy, _ = old
        x, y = (v+MARGIN for v in entry["canvas_offset_x1"])
        h, w = old_matrix.shape
        assert np.array_equal(matrix[y:y+h, x:x+w], old_matrix)
        assert (x-cx, y-cy) == (-ox, -oy)
        matrix[y:y+h, x:x+w] = transparent
        assert (matrix == transparent).all()
    path.write_bytes(patched)
    return (width, height), anchor, digest(patched)


def downscale(pixels):
    h, w, _ = pixels.shape
    blocks = pixels.astype(np.uint32).reshape(h//2, 2, w//2, 2, 4)
    weights = blocks[..., 3]
    total = weights.sum(axis=(1, 3))
    weighted = (blocks[..., :3] * weights[..., None]).sum(axis=(1, 3))
    result = np.zeros((h//2, w//2, 4), dtype=np.uint8)
    result[..., 3] = np.rint(total / 4).astype(np.uint8)
    result[..., :3] = np.rint(weighted / np.maximum(total[..., None], 1)).astype(np.uint8)
    result[result[..., 3] == 0] = 0
    return result.tobytes()


def mix(left, right, fraction):
    return np.rint(left.astype(np.float32)*(1-fraction) +
                   right.astype(np.float32)*fraction).astype(np.uint8)


def build(output, contract):
    spatial = json.loads(read_checked(SPATIAL/"manifest.json", contract["spatial_manifest_sha256"]))
    temporal = json.loads(read_checked(TEMPORAL/"manifest.json", contract["temporal_manifest_sha256"]))
    read_checked(RUNS.parent/"source.bam", contract["source_bam_sha256"])
    cycle, = temporal["timing"]["cycles"]
    assert cycle["duration_rational"] == [35, 15] and not cycle["loop_closed"]
    assert cycle["phase_durations_rational"] == [[1, 30]] * 70
    output.mkdir()
    dims, anchor, bam_hash = carrier(spatial, output/"SPSTONES.bam")
    assert list(dims) == contract["logical_size_x1"] and list(anchor) == contract["anchor_x1"]
    assert bam_hash == contract["carrier_sha256"]
    width, height = (v*4 for v in dims)
    pad = MARGIN*4
    masks = {}
    for index in cycle["native_slots"]:
        entry = spatial["frames"][index]
        path = SPATIAL / entry["aligned_rgba_xn"]
        read_checked(path, entry["aligned_rgba_xn_sha256"])
        with Image.open(path) as image:
            nearest = np.pad(np.array(image.getchannel("A")), pad)
        assert nearest.shape == (height, width)
        traced, _ = potrace_alpha(nearest, threshold=0, alphamax=1.334, opttolerance=.1,
                                  supersample=8, band=10000)
        masks[index] = nearest, traced

    for phase, index in enumerate(cycle["timeline_frame_indices"]):
        frame = temporal["frames"][index]
        left, right = frame["temporal_source_frames"]
        fraction = frame["temporal_fraction"]
        expected, traced = (mix(a, b, fraction) for a,b in zip(masks[left], masks[right], strict=True))
        x, y, x2, y2 = (v+pad for v in frame["runtime_crop_box_x4"])
        w, h = frame["physical_size_x4"]
        raw = read_checked(TEMPORAL/frame["straight_raw_rgba_x4"], frame["straight_raw_rgba_x4_sha256"])
        rgba = np.zeros((height, width, 4), np.uint8)
        rgba[y:y2, x:x2] = np.frombuffer(raw, np.uint8).reshape(h, w, 4)
        np.testing.assert_array_equal(rgba[..., 3], expected)
        visible = expected > 0
        added = (traced > 0) & ~visible
        if added.any():
            yy, xx = ndimage.distance_transform_edt(~visible, return_distances=False, return_indices=True)
            rgba[added, :3] = rgba[yy[added], xx[added], :3]
        rgba[..., 3] = traced
        result = downscale(rgba)
        if digest(result) != contract["frames_sha256"][phase]:
            raise ValueError(f"Installed phase SHA-256 differs: {phase}")
        (output/f"EFX4-SPSTONES-frame{phase:03d}.rgba").write_bytes(result)
    print(f"{len(cycle['timeline_frame_indices'])} phases and BAM verified against Steam dev")


if __name__ == "__main__":
    parser = ArgumentParser(description="Rebuild the approved SPSTONES x2 release inputs")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.output, json.loads(Path(__file__).with_name("contract.json").read_bytes()))
